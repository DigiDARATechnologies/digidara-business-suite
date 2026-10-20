"""Internal DigiDARA tenant, plan and access administration."""
import json
from datetime import datetime, timezone
from functools import wraps

from flask import Blueprint, jsonify, request

from extensions import db
from models import ActivityLog, Tenant, User
from models.billing import CrmPaymentPageIntent, CrmSubscription
from services import plan_service
from services.billing_usage_service import month_summary
from services.super_admin_service import is_super_admin
from .utils import current_user, login_required

bp = Blueprint("super_admin", __name__, url_prefix="/api/super-admin")

ALLOWED_ACCESS_STATUSES = {"trialing", "active", "past_due", "expired", "cancelled", "halted"}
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
        "created_at": tenant.created_at.isoformat() if tenant.created_at else None,
        "plan_code": current["plan_code"],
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
        "plans": [{"code": plan["code"], "name": plan["name"]} for plan in plan_service.PLAN_CATALOG],
        "tenants": [tenant_payload(tenant, by_tenant.get(tenant.id, [])) for tenant in rows],
    })


@bp.patch("/tenants/<int:tenant_id>")
@super_admin_required
def update_tenant(tenant_id):
    tenant = db.session.get(Tenant, tenant_id)
    if not tenant:
        return jsonify({"message": "Tenant not found."}), 404
    actor = current_user()
    data = request.get_json(silent=True) or {}
    changed = {}

    if "plan_code" in data:
        code = str(data["plan_code"] or "").strip().lower()
        if code not in plan_service.PLANS:
            return jsonify({"message": "Select Basic, Pro or Premium."}), 400
        tenant.plan_code = code
        changed["plan_code"] = code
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
        try:
            extra_users = int(data["extra_user_count"])
        except (TypeError, ValueError):
            return jsonify({"message": "Extra users must be a whole number."}), 400
        if extra_users < 0 or extra_users > 1000:
            return jsonify({"message": "Extra users must be between 0 and 1000."}), 400
        tenant.extra_user_count = extra_users
        changed["extra_user_count"] = extra_users
    if "billing_exempt" in data:
        if type(data["billing_exempt"]) is not bool:
            return jsonify({"message": "Internal-company exemption must be true or false."}), 400
        exempt = data["billing_exempt"]
        tenant.billing_exempt = exempt
        if exempt:
            tenant.billing_exemption_reason = str(data.get("billing_exemption_reason") or "Granted by DigiDARA Super Admin").strip()[:190]
            tenant.plan_code = "premium"
            tenant.subscription_status = "exempt"
            tenant.current_period_end = None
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
    db.session.commit()
    return jsonify({"message": f"{tenant.name} access updated.", "tenant": tenant_payload(tenant)})
