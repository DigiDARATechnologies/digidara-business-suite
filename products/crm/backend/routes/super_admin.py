"""Internal DigiDARA tenant, plan and access administration."""
import json
from datetime import datetime, timezone
from functools import wraps

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import MetaData, Table, inspect
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import ActivityLog, AuthSession, Tenant, User
from models.billing import CrmPaymentPageIntent, CrmSubscription, CrmSubscriptionHistory
from services import plan_service
from services.billing_usage_service import month_summary
from services import razorpay_service
from services.super_admin_service import is_super_admin
from services.subscription_catalog import CATALOGUE_VERSION, PLANS, PLAN_DEFINITIONS
from .utils import current_user, login_required

bp = Blueprint("super_admin", __name__, url_prefix="/api/super-admin")

ALLOWED_ACCESS_STATUSES = {"trialing", "active", "past_due", "expired", "cancelled", "halted", "suspended"}
ALLOWED_TENANT_STATUSES = {"active", "suspended"}


def super_admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not is_super_admin(current_user()):
            return jsonify({"message": "DigiDARA Super Admin access required."}), 403
        return fn(*args, **kwargs)
    return wrapper


def parse_date(value):
    if value in (None, ""):
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Expiration must be a valid date and time.") from exc
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def tenant_payload(tenant, users=None):
    users = users if users is not None else User.query.filter_by(tenant_id=tenant.id).order_by(User.created_at, User.id).all()
    current = plan_service.state(tenant)
    latest_subscription = CrmSubscription.query.filter_by(tenant_id=tenant.id).order_by(CrmSubscription.id.desc()).first()
    latest_payment_page_purchase = CrmPaymentPageIntent.query.filter_by(
        tenant_id=tenant.id, status="paid",
    ).order_by(CrmPaymentPageIntent.paid_at.desc(), CrmPaymentPageIntent.id.desc()).first()
    provider_usage = month_summary(tenant.id)
    return {
        "id": tenant.id,
        "name": tenant.name,
        "slug": tenant.slug,
        "tenant_status": tenant.status,
        "deleted_at": tenant.deleted_at.isoformat() if tenant.deleted_at else None,
        "created_at": tenant.created_at.isoformat() if tenant.created_at else None,
        "plan_code": current["plan_code"],
        "catalogue_version": tenant.entitlement_version,
        "subscription_status": current["status"],
        "stored_subscription_status": tenant.subscription_status,
        "current_period_end": current["period_end"].isoformat() if current["period_end"] else None,
        "read_only": current["read_only"],
        "billing_exempt": bool(tenant.billing_exempt),
        "billing_exemption_reason": tenant.billing_exemption_reason,
        "extra_user_count": int(tenant.extra_user_count or 0),
        "limits": current["limits"],
        "usage": plan_service.usage(tenant.id),
        "provider_usage": provider_usage,
        "payment": {
            "status": latest_subscription.status,
            "plan_code": latest_subscription.plan_code,
            "current_period_end": latest_subscription.current_period_end.isoformat() if latest_subscription.current_period_end else None,
            "razorpay_subscription_id": latest_subscription.razorpay_subscription_id,
            "razorpay_customer_id": latest_subscription.razorpay_customer_id,
            "updated_at": latest_subscription.updated_at.isoformat() if latest_subscription.updated_at else None,
        } if latest_subscription else None,
        "payment_page_purchase": {
            "status": latest_payment_page_purchase.status,
            "plan_code": latest_payment_page_purchase.plan_code,
            "email": latest_payment_page_purchase.email,
            "razorpay_payment_id": latest_payment_page_purchase.razorpay_payment_id,
            "amount_paise": latest_payment_page_purchase.amount_paise,
            "paid_at": latest_payment_page_purchase.paid_at.isoformat() if latest_payment_page_purchase.paid_at else None,
        } if latest_payment_page_purchase else None,
        "emails": [{
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "is_active": bool(user.is_active),
            "email_verified": bool(user.email_verified_at),
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "last_login": user.last_login.isoformat() if user.last_login else None,
        } for user in users],
    }


@bp.get("/tenants")
@super_admin_required
def tenants():
    rows = Tenant.query.order_by(Tenant.created_at.desc(), Tenant.id.desc()).all()
    users = User.query.order_by(User.created_at, User.id).all()
    by_tenant = {}
    for user in users:
        by_tenant.setdefault(user.tenant_id, []).append(user)
    return jsonify({
        "plans": [{"code": plan["code"], "name": plan["name"]} for plan in PLAN_DEFINITIONS],
        "tenants": [tenant_payload(tenant, by_tenant.get(tenant.id, [])) for tenant in rows if tenant.status != "deleted"],
        "deleted_tenants": [tenant_payload(tenant, by_tenant.get(tenant.id, [])) for tenant in rows if tenant.status == "deleted"],
    })


@bp.patch("/tenants/<int:tenant_id>")
@super_admin_required
def update_tenant(tenant_id):
    tenant = db.session.get(Tenant, tenant_id)
    if not tenant:
        return jsonify({"message": "Tenant not found."}), 404
    if tenant.status == "deleted":
        return jsonify({"message": "Restore this tenant from the Recycle Bin before editing it."}), 409
    actor = current_user()
    data = request.get_json(silent=True) or {}
    changed = {}
    before_plan = tenant.plan_code
    before_status = tenant.subscription_status

    if "plan_code" in data:
        code = str(data["plan_code"] or "").strip().lower()
        if code not in PLANS:
            return jsonify({"message": "Select Starter, Growth, Pro or Business."}), 400
        tenant.plan_code = code
        tenant.entitlement_version = CATALOGUE_VERSION
        tenant.extra_user_count = 0
        if tenant.subscription_started_at is None or before_plan != code:
            tenant.subscription_started_at = datetime.utcnow()
        changed["plan_code"] = code
        changed["catalogue_version"] = CATALOGUE_VERSION
    if "subscription_status" in data:
        status = str(data["subscription_status"] or "").strip().lower()
        if status not in ALLOWED_ACCESS_STATUSES:
            return jsonify({"message": "Invalid subscription status."}), 400
        tenant.subscription_status = status
        changed["subscription_status"] = status
    if "current_period_end" in data:
        try:
            tenant.current_period_end = parse_date(data["current_period_end"])
        except ValueError as exc:
            return jsonify({"message": str(exc)}), 400
        changed["current_period_end"] = tenant.current_period_end.isoformat() if tenant.current_period_end else None
    if "extra_user_count" in data:
        return jsonify({"message": "Additional employee licenses are not supported.", "code": "EMPLOYEE_LIMIT_REACHED"}), 400
    if "billing_exempt" in data:
        if type(data["billing_exempt"]) is not bool:
            return jsonify({"message": "Internal-company exemption must be true or false."}), 400
        exempt = data["billing_exempt"]
        tenant.billing_exempt = exempt
        if exempt:
            tenant.billing_exemption_reason = str(data.get("billing_exemption_reason") or "Granted by DigiDARA Super Admin").strip()[:190]
            tenant.plan_code = "business"
            tenant.entitlement_version = CATALOGUE_VERSION
            tenant.subscription_status = "exempt"
            tenant.current_period_end = None
            tenant.extra_user_count = 0
        else:
            tenant.billing_exemption_reason = None
            if tenant.subscription_status == "exempt":
                tenant.subscription_status = "active"
        changed["billing_exempt"] = exempt
    if "tenant_status" in data:
        status = str(data["tenant_status"] or "").strip().lower()
        if status not in ALLOWED_TENANT_STATUSES:
            return jsonify({"message": "Tenant status must be active or suspended."}), 400
        if tenant.id == actor.tenant_id and status != "active":
            return jsonify({"message": "You cannot suspend the internal Super Admin tenant."}), 400
        tenant.status = status
        changed["tenant_status"] = status

    if not changed:
        return jsonify({"message": "No tenant access changes were supplied."}), 400

    db.session.add(ActivityLog(
        tenant_id=tenant.id,
        user_id=actor.id,
        action="super_admin_updated_tenant_access",
        entity_type="tenant",
        entity_id=tenant.id,
        entity_name=tenant.name,
        meta=json.dumps(changed, ensure_ascii=False, default=str),
    ))
    if any(key in changed for key in ("plan_code", "subscription_status", "billing_exempt")):
        db.session.add(CrmSubscriptionHistory(
            tenant_id=tenant.id,
            from_plan_code=before_plan,
            to_plan_code=tenant.plan_code,
            from_status=before_status,
            to_status=tenant.subscription_status,
            reason=str(data.get("reason") or "Authorized Super Admin update").strip()[:255],
            metadata_json=json.dumps(changed, ensure_ascii=False, default=str),
            changed_by=actor.id,
        ))
    db.session.commit()
    return jsonify({"message": f"{tenant.name} access updated.", "tenant": tenant_payload(tenant)})


@bp.delete("/tenants/<int:tenant_id>")
@super_admin_required
def recycle_tenant(tenant_id):
    tenant = db.session.get(Tenant, tenant_id)
    if not tenant:
        return jsonify({"message": "Tenant not found."}), 404
    actor = current_user()
    if tenant.id == actor.tenant_id:
        return jsonify({"message": "You cannot delete the internal Super Admin tenant."}), 400
    if tenant.status == "deleted":
        return jsonify({"message": "Tenant is already in the Recycle Bin."}), 409

    tenant.status = "deleted"
    tenant.deleted_at = datetime.utcnow()
    db.session.add(ActivityLog(
        tenant_id=tenant.id,
        user_id=actor.id,
        action="super_admin_recycled_tenant",
        entity_type="tenant",
        entity_id=tenant.id,
        entity_name=tenant.name,
        meta=json.dumps({"deleted_at": tenant.deleted_at.isoformat()}),
    ))
    db.session.commit()
    return jsonify({"message": f"{tenant.name} moved to the Recycle Bin.", "tenant": tenant_payload(tenant)})


@bp.post("/tenants/<int:tenant_id>/restore")
@super_admin_required
def restore_tenant(tenant_id):
    tenant = db.session.get(Tenant, tenant_id)
    if not tenant:
        return jsonify({"message": "Tenant not found."}), 404
    if tenant.status != "deleted":
        return jsonify({"message": "Only tenants in the Recycle Bin can be restored."}), 409

    tenant.status = "active"
    tenant.deleted_at = None
    actor = current_user()
    db.session.add(ActivityLog(
        tenant_id=tenant.id,
        user_id=actor.id,
        action="super_admin_restored_tenant",
        entity_type="tenant",
        entity_id=tenant.id,
        entity_name=tenant.name,
    ))
    db.session.commit()
    return jsonify({"message": f"{tenant.name} restored with all CRM data.", "tenant": tenant_payload(tenant)})


def permanently_delete_tenant_rows(tenant_id):
    """Delete every row directly owned by a tenant, children before parents."""
    # Older deployments created this table before Google workspace ownership
    # moved to user_identities. It is intentionally not an active ORM model,
    # but its RESTRICT foreign key still blocks permanent tenant deletion.
    # Reflect only this allow-listed legacy table so installations that never
    # had it remain compatible.
    legacy_tables = {"google_signup_owners": "tenant_id"}
    database_inspector = inspect(db.engine)
    existing_tables = set(database_inspector.get_table_names())
    for table_name, column_name in legacy_tables.items():
        if table_name not in existing_tables:
            continue
        table = Table(table_name, MetaData(), autoload_with=db.engine)
        if column_name in table.c:
            db.session.execute(table.delete().where(table.c[column_name] == tenant_id))

    user_ids = [row[0] for row in db.session.query(User.id).filter_by(tenant_id=tenant_id).all()]
    if user_ids:
        AuthSession.query.filter(AuthSession.user_id.in_(user_ids)).delete(synchronize_session="fetch")

    for table in reversed(db.metadata.sorted_tables):
        if table.name == Tenant.__tablename__:
            continue
        scope_column = next((
            column for column in table.columns
            if any(foreign_key.target_fullname == "tenants.id" for foreign_key in column.foreign_keys)
        ), None)
        if scope_column is not None:
            db.session.execute(table.delete().where(scope_column == tenant_id))

    db.session.execute(Tenant.__table__.delete().where(Tenant.id == tenant_id))


@bp.delete("/tenants/<int:tenant_id>/permanent")
@super_admin_required
def permanently_delete_tenant(tenant_id):
    tenant = db.session.get(Tenant, tenant_id)
    if not tenant:
        return jsonify({"message": "Tenant not found."}), 404
    actor = current_user()
    if tenant.id == actor.tenant_id:
        return jsonify({"message": "You cannot delete the internal Super Admin tenant."}), 400
    if tenant.status != "deleted":
        return jsonify({"message": "Move the tenant to the Recycle Bin before permanent deletion."}), 409

    data = request.get_json(silent=True) or {}
    if str(data.get("confirm_slug") or "").strip() != tenant.slug:
        return jsonify({"message": f"Type {tenant.slug} to confirm permanent deletion."}), 400

    subscriptions = CrmSubscription.query.filter(
        CrmSubscription.tenant_id == tenant.id,
        CrmSubscription.razorpay_subscription_id.isnot(None),
        CrmSubscription.status.notin_(("cancelled", "completed")),
    ).all()
    try:
        for subscription in subscriptions:
            razorpay_service.cancel_subscription(subscription.razorpay_subscription_id, cancel_at_cycle_end=False)
    except razorpay_service.RazorpayError as exc:
        db.session.rollback()
        return jsonify({"message": f"Razorpay subscription could not be cancelled, so no CRM data was deleted: {exc}"}), 502

    deleted_name = tenant.name
    deleted_slug = tenant.slug
    try:
        permanently_delete_tenant_rows(tenant.id)
        db.session.add(ActivityLog(
            tenant_id=actor.tenant_id,
            user_id=actor.id,
            action="super_admin_permanently_deleted_tenant",
            entity_type="tenant",
            entity_id=tenant_id,
            entity_name=deleted_name,
            meta=json.dumps({"slug": deleted_slug}),
        ))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.exception("Permanent tenant deletion blocked tenant_id=%s", tenant_id)
        return jsonify({
            "message": "Tenant data could not be permanently deleted because a related database record still exists. No data was deleted; check the server log for the blocking table."
        }), 409
    return jsonify({
        "message": f"{deleted_name} and all of its CRM data were permanently deleted. Its users can sign up again.",
        "deleted_tenant_id": tenant_id,
    })
