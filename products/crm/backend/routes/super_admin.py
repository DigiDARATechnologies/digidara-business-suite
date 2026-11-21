"""Internal DigiDARA tenant, plan and access administration."""
import json
from datetime import datetime, timezone
from functools import wraps

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt
from sqlalchemy import MetaData, Table, inspect
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import ActivityLog, AuthSession, Tenant, User
from models.billing import CrmPaymentPageIntent, CrmSubscription, CrmSubscriptionHistory
from services import plan_service
from services.billing_usage_service import month_summary
from services import razorpay_service
from services.super_admin_service import (
    UNLOCK_HEADER, check_unlock_credentials, is_super_admin, issue_unlock_token,
    unlock_configured, unlock_minutes, unlock_token_valid,
)
from services.subscription_catalog import CATALOGUE_VERSION, PLANS, PLAN_DEFINITIONS
from .utils import current_user, login_required

bp = Blueprint("super_admin", __name__, url_prefix="/api/super-admin")

ALLOWED_ACCESS_STATUSES = {"trialing", "active", "past_due", "expired", "cancelled", "halted", "suspended"}
ALLOWED_TENANT_STATUSES = {"active", "suspended"}


def _session_id():
    return str((get_jwt() or {}).get("sid") or "")


def internal_admin_required(fn):
    """Signed in as the internal DigiDARA admin (the shared company login)."""
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not is_super_admin(current_user()):
            return jsonify({"message": "DigiDARA Super Admin access required."}), 403
        return fn(*args, **kwargs)
    return wrapper


def super_admin_required(fn):
    """Internal admin AND a valid Super Admin unlock (second credential)."""
    @wraps(fn)
    @internal_admin_required
    def wrapper(*args, **kwargs):
        if not unlock_token_valid(request.headers.get(UNLOCK_HEADER, ""), current_user(), _session_id()):
            return jsonify({
                "message": "Enter the Super Admin username and password to open this page.",
                "code": "super_admin_locked",
            }), 403
        return fn(*args, **kwargs)
    return wrapper


def _audit(action, detail=""):
    actor = current_user()
    db.session.add(ActivityLog(
        tenant_id=actor.tenant_id, user_id=actor.id, action=action,
        entity_type="super_admin", entity_id=None, entity_name=detail[:250] or None,
        meta=json.dumps({"ip": request.remote_addr, "user_agent": str(request.user_agent)[:200]}),
    ))


UNLOCK_FAILURE_LIMIT = 5
UNLOCK_WINDOW_SECONDS = 15 * 60


def _failures_wait(scope, key, limit):
    """Seconds left in the window when ``limit`` failures were already recorded."""
    import time
    from models import AuthRateLimit
    from routes.auth import rate_bucket_hash

    window_id = int(time.time() // UNLOCK_WINDOW_SECONDS)
    row = db.session.get(AuthRateLimit, rate_bucket_hash(scope, key, window_id))
    if row is None or row.attempts < limit:
        return 0
    return max(1, int((window_id + 1) * UNLOCK_WINDOW_SECONDS - time.time()))


@bp.get("/session")
@internal_admin_required
def unlock_session():
    """Whether the console is configured and whether this browser holds a valid unlock."""
    return jsonify({
        "configured": unlock_configured(),
        "unlocked": unlock_token_valid(request.headers.get(UNLOCK_HEADER, ""), current_user(), _session_id()),
        "unlock_minutes": unlock_minutes(),
    })


@bp.post("/unlock")
@internal_admin_required
def unlock():
    from routes.auth import client_ip
    from security import consume_rate_limit

    if not unlock_configured():
        return jsonify({"message": "Super Admin login is not set up on the server yet.", "code": "super_admin_not_configured"}), 503
    actor = current_user()
    # Only failed attempts count (several people share the company login).
    buckets = (("sa_unlock_user", str(actor.id), UNLOCK_FAILURE_LIMIT), ("sa_unlock_ip", client_ip(), UNLOCK_FAILURE_LIMIT * 2))
    wait = max(_failures_wait(scope, key, limit) for scope, key, limit in buckets)
    if wait:
        _audit("super_admin_unlock_blocked", "Too many wrong attempts")
        db.session.commit()
        return jsonify({"message": f"Too many wrong attempts. Try again in {max(1, -(-wait // 60))} minute(s).", "retry_after": wait}), 429
    data = request.get_json(silent=True) or {}
    if not check_unlock_credentials(data.get("username"), data.get("password")):
        for scope, key, limit in buckets:
            consume_rate_limit(scope, key, limit, UNLOCK_WINDOW_SECONDS)
        _audit("super_admin_unlock_failed", "Wrong Super Admin username or password")
        db.session.commit()
        # 400, not 401: the CRM client treats 401 as "company login expired" and signs out.
        return jsonify({"message": "Wrong Super Admin username or password.", "code": "super_admin_wrong_credentials"}), 400
    _audit("super_admin_unlocked", f"Unlocked for {unlock_minutes()} minutes")
    db.session.commit()
    return jsonify({
        "token": issue_unlock_token(actor, _session_id()),
        "expires_in": unlock_minutes() * 60,
    })


@bp.post("/lock")
@internal_admin_required
def lock():
    _audit("super_admin_locked", "Locked")
    db.session.commit()
    return jsonify({"status": "locked"})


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



# --------------------------------------------------------------------------
# Read-only Dashboard and Tenant Details (Super Admin console tabs)
# --------------------------------------------------------------------------

PAYMENT_CATEGORIES = ("paid", "trial", "expired", "exempt", "suspended", "other")
PAID_STATUSES = {"active", "past_due"}
EXPIRED_STATUSES = {"expired", "cancelled", "halted"}
TENANT_SORTS = {"created_at", "name", "users", "last_active", "paid_at", "period_end"}


def _iso(value):
    return value.isoformat() if value else None


def payment_category(tenant, current=None):
    """One word for "has this workspace paid?", derived from the billing state."""
    current = current or plan_service.state(tenant)
    if tenant.status == "suspended" or current["status"] == "suspended":
        return "suspended"
    if current["status"] == "exempt":
        return "exempt"
    if current["status"] in PAID_STATUSES and not current["read_only"]:
        return "paid"
    if current["status"] == "trialing" and not current["read_only"]:
        return "trial"
    if current["read_only"] or current["status"] in EXPIRED_STATUSES:
        return "expired"
    return "other"


def _tenant_facts(tenant_ids):
    """Per-tenant aggregates in a fixed number of grouped queries (no N+1)."""
    from sqlalchemy import func

    facts = {tenant_id: {"users": 0, "last_active": None, "owner": None, "paid_total_paise": 0,
                         "payments": 0, "last_paid_at": None, "subscription": None}
             for tenant_id in tenant_ids}
    if not tenant_ids:
        return facts
    for tenant_id, users, last_active in db.session.query(
        User.tenant_id, func.count(User.id), func.max(User.last_login),
    ).filter(User.tenant_id.in_(tenant_ids)).group_by(User.tenant_id):
        facts[tenant_id].update(users=int(users or 0), last_active=last_active)
    owner_ids = [row[0] for row in db.session.query(func.min(User.id)).filter(
        User.tenant_id.in_(tenant_ids), User.role == "admin",
    ).group_by(User.tenant_id)]
    for owner in (User.query.filter(User.id.in_(owner_ids)).all() if owner_ids else []):
        facts[owner.tenant_id]["owner"] = {"id": owner.id, "name": owner.name, "email": owner.email}
    for tenant_id, total, count, last_paid in db.session.query(
        CrmPaymentPageIntent.tenant_id, func.sum(CrmPaymentPageIntent.amount_paise),
        func.count(CrmPaymentPageIntent.id), func.max(CrmPaymentPageIntent.paid_at),
    ).filter(
        CrmPaymentPageIntent.tenant_id.in_(tenant_ids), CrmPaymentPageIntent.status == "paid",
    ).group_by(CrmPaymentPageIntent.tenant_id):
        facts[tenant_id].update(paid_total_paise=int(total or 0), payments=int(count or 0), last_paid_at=last_paid)
    latest_ids = [row[0] for row in db.session.query(func.max(CrmSubscription.id)).filter(
        CrmSubscription.tenant_id.in_(tenant_ids),
    ).group_by(CrmSubscription.tenant_id)]
    for sub in (CrmSubscription.query.filter(CrmSubscription.id.in_(latest_ids)).all() if latest_ids else []):
        facts[sub.tenant_id]["subscription"] = sub
    return facts


def _tenant_row(tenant, fact, current=None):
    current = current or plan_service.state(tenant)
    sub = fact["subscription"]
    paid_at = fact["last_paid_at"]
    if sub is not None and sub.status in PAID_STATUSES and sub.created_at:
        paid_at = max(value for value in (paid_at, sub.created_at) if value)
    return {
        "id": tenant.id,
        "name": tenant.name,
        "slug": tenant.slug,
        "tenant_status": tenant.status,
        "owner": fact["owner"],
        "plan_code": current["plan_code"],
        "subscription_status": current["status"],
        "payment_category": payment_category(tenant, current),
        "paid_total_paise": fact["paid_total_paise"],
        "payments": fact["payments"],
        "paid_at": _iso(paid_at),
        "subscription_started_at": _iso(tenant.subscription_started_at),
        "period_end": _iso(current["period_end"]),
        "users": fact["users"],
        "created_at": _iso(tenant.created_at),
        "last_active": _iso(fact["last_active"]),
        "razorpay_subscription_status": sub.status if sub else None,
    }


def _parse_day(value, end=False):
    if not value:
        return None
    try:
        day = datetime.strptime(str(value)[:10], "%Y-%m-%d")
    except ValueError:
        return None
    return day.replace(hour=23, minute=59, second=59) if end else day


def _last_twelve_months(now):
    months = []
    for back in range(11, -1, -1):
        year, month = now.year, now.month - back
        while month <= 0:
            month += 12
            year -= 1
        months.append(f"{year:04d}-{month:02d}")
    return months


@bp.get("/overview")
@super_admin_required
def overview():
    """Dashboard numbers. Revenue only counts payments that store an amount."""
    from collections import Counter

    tenants = Tenant.query.filter(Tenant.status != "deleted").all()
    facts = _tenant_facts([tenant.id for tenant in tenants])
    rows = [_tenant_row(tenant, facts[tenant.id]) for tenant in tenants]
    categories = Counter(row["payment_category"] for row in rows)
    created = Counter(row["created_at"][:7] for row in rows if row["created_at"])
    recent = sorted((row for row in rows if row["payment_category"] == "paid"),
                    key=lambda row: row["paid_at"] or "", reverse=True)[:8]
    recorded = db.session.query(
        db.func.coalesce(db.func.sum(CrmPaymentPageIntent.amount_paise), 0), db.func.count(CrmPaymentPageIntent.id),
    ).filter(CrmPaymentPageIntent.status == "paid").one()
    return jsonify({
        "totals": {
            "tenants": len(rows),
            "paid": categories["paid"],
            "trial": categories["trial"],
            "expired": categories["expired"],
            "exempt": categories["exempt"],
            "suspended": categories["suspended"],
            "users": sum(row["users"] for row in rows),
            "deleted": Tenant.query.filter_by(status="deleted").count(),
        },
        "revenue": {
            "recorded_paise": int(recorded[0] or 0),
            "recorded_payments": int(recorded[1] or 0),
            "note": "Only Razorpay Payment Page purchases store an amount. Subscription charges are not included.",
        },
        "new_tenants_by_month": [{"month": month, "count": created.get(month, 0)}
                                 for month in _last_twelve_months(datetime.utcnow())],
        "plan_distribution": [{"plan_code": code, "count": count}
                              for code, count in Counter(row["plan_code"] for row in rows).most_common()],
        "category_distribution": [{"category": key, "count": categories.get(key, 0)} for key in PAYMENT_CATEGORIES],
        "recently_paid": recent,
    })


@bp.get("/tenant-list")
@super_admin_required
def tenant_list():
    """Paginated, searchable, filterable, sortable tenant table (read-only)."""
    args = request.args
    try:
        page = max(1, int(args.get("page") or 1))
        per_page = max(5, min(100, int(args.get("per_page") or 25)))
    except ValueError:
        return jsonify({"message": "page and per_page must be numbers."}), 400
    query = Tenant.query.filter(Tenant.status != "deleted")
    created_from, created_to = _parse_day(args.get("from")), _parse_day(args.get("to"), end=True)
    if created_from:
        query = query.filter(Tenant.created_at >= created_from)
    if created_to:
        query = query.filter(Tenant.created_at <= created_to)
    search = str(args.get("search") or "").strip().lower()[:100]
    if search:
        like = f"%{search}%"
        matching_users = db.session.query(User.tenant_id).filter(
            db.or_(db.func.lower(User.email).like(like), db.func.lower(User.name).like(like)))
        query = query.filter(db.or_(
            db.func.lower(Tenant.name).like(like), db.func.lower(Tenant.slug).like(like), Tenant.id.in_(matching_users),
        ))
    tenants = query.all()
    # The paid/trial/expired category and the effective plan come from the
    # billing state, so they are filtered after loading the light tenant rows.
    states = {tenant.id: plan_service.state(tenant) for tenant in tenants}
    category = str(args.get("status") or "").strip().lower()
    plan = str(args.get("plan") or "").strip().lower()
    if category in PAYMENT_CATEGORIES:
        tenants = [tenant for tenant in tenants if payment_category(tenant, states[tenant.id]) == category]
    if plan:
        tenants = [tenant for tenant in tenants if states[tenant.id]["plan_code"] == plan]
    facts = _tenant_facts([tenant.id for tenant in tenants])
    rows = [_tenant_row(tenant, facts[tenant.id], states[tenant.id]) for tenant in tenants]
    sort = args.get("sort") if args.get("sort") in TENANT_SORTS else "created_at"
    descending = str(args.get("order") or "desc").lower() != "asc"
    if sort == "name":
        rows.sort(key=lambda row: str(row["name"] or "").lower(), reverse=descending)
    elif sort == "users":
        rows.sort(key=lambda row: row["users"], reverse=descending)
    else:
        present = sorted((row for row in rows if row[sort]), key=lambda row: row[sort], reverse=descending)
        rows = present + [row for row in rows if not row[sort]]
    total = len(rows)
    start = (page - 1) * per_page
    return jsonify({
        "items": rows[start:start + per_page],
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": max(1, -(-total // per_page)),
        "plans": [{"code": item["code"], "name": item["name"]} for item in PLAN_DEFINITIONS],
    })


@bp.get("/tenants/<int:tenant_id>")
@super_admin_required
def tenant_detail(tenant_id):
    """Everything stored about one workspace, including payment history (read-only)."""
    tenant = db.session.get(Tenant, tenant_id)
    if not tenant:
        return jsonify({"message": "Tenant not found."}), 404
    payload = tenant_payload(tenant)
    payload["summary"] = _tenant_row(tenant, _tenant_facts([tenant.id])[tenant.id])
    payload["payment_page_purchases"] = [{
        "id": row.id, "status": row.status, "plan_code": row.plan_code, "email": row.email,
        "amount_paise": row.amount_paise, "extra_user_count": row.extra_user_count,
        "razorpay_payment_id": row.razorpay_payment_id, "created_at": _iso(row.created_at), "paid_at": _iso(row.paid_at),
    } for row in CrmPaymentPageIntent.query.filter_by(tenant_id=tenant.id).order_by(CrmPaymentPageIntent.id.desc()).limit(100)]
    payload["subscriptions"] = [{
        "id": row.id, "status": row.status, "plan_code": row.plan_code, "extra_user_count": row.extra_user_count,
        "razorpay_subscription_id": row.razorpay_subscription_id, "current_period_end": _iso(row.current_period_end),
        "created_at": _iso(row.created_at), "updated_at": _iso(row.updated_at),
    } for row in CrmSubscription.query.filter_by(tenant_id=tenant.id).order_by(CrmSubscription.id.desc()).limit(100)]
    payload["subscription_history"] = [{
        "id": row.id, "from_plan_code": row.from_plan_code, "to_plan_code": row.to_plan_code,
        "from_status": row.from_status, "to_status": row.to_status, "reason": row.reason, "changed_at": _iso(row.changed_at),
    } for row in CrmSubscriptionHistory.query.filter_by(tenant_id=tenant.id).order_by(CrmSubscriptionHistory.id.desc()).limit(100)]
    return jsonify(payload)
