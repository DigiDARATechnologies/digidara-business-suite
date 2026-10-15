"""Plan & Billing: plans, current subscription + usage, Razorpay checkout,
cancel, and the payment webhook. Also registers the app-wide plan check."""
import json
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Tenant, User
from models.billing import CrmPaymentEvent, CrmPlan, CrmSubscription
from routes.utils import admin_required, current_tenant_id, current_user, log_activity, login_required
from services import plan_service, razorpay_service

bp = Blueprint("billing", __name__, url_prefix="/api/billing")

# Razorpay status -> workspace subscription_status
_GRANTS_PLAN = {"active", "authenticated"}
_STATUS = {"pending": "past_due", "halted": "halted", "cancelled": "cancelled", "completed": "cancelled", "expired": "expired"}


@bp.before_app_request
def _enforce_plan():
    """One place for every plan limit (services/plan_service.ENDPOINT_RULES)."""
    if not request.path.startswith("/api/") or request.endpoint in (None, "billing.webhook"):
        return None
    try:
        verify_jwt_in_request(optional=True)
        identity = get_jwt_identity()
    except Exception:
        return None  # the route's own auth decides
    if not identity:
        return None
    user = db.session.get(User, int(identity))
    tenant = db.session.get(Tenant, user.tenant_id) if user and user.tenant_id else None
    problem = plan_service.enforce_request(request, tenant)
    if problem:
        return jsonify({"message": str(problem), "code": problem.code}), 402
    return None


def _plan_dict(plan):
    return {key: plan[key] for key in (
        "code", "name", "price_paise", "users", "extra_user_paise", "workflows", "sources",
        "campaigns", "ai_followups", "ai_chat", "custom_roles", "support",
    )}


@bp.get("/plans")
@login_required
def plans():
    return jsonify({"plans": [_plan_dict(plan) for plan in plan_service.PLAN_CATALOG], "gst_note": "Prices exclude 18% GST."})


@bp.get("/subscription")
@login_required
def subscription():
    tenant = db.session.get(Tenant, current_tenant_id())
    current = plan_service.state(tenant)
    return jsonify({
        "status": current["status"],
        "plan_code": current["plan_code"],
        "read_only": current["read_only"],
        "period_end": current["period_end"].isoformat() if current["period_end"] else None,
        "limits": current["limits"],
        "usage": plan_service.usage(tenant.id),
        "online_payment": razorpay_service.configured() and razorpay_service.checkout_enabled(),
    })


@bp.post("/checkout")
@admin_required
def checkout():
    if not razorpay_service.checkout_enabled():
        return jsonify({"message": razorpay_service.CHECKOUT_CLOSED_MESSAGE}), 503
    code = (request.get_json(silent=True) or {}).get("plan_code")
    if code not in plan_service.PLANS:
        return jsonify({"message": "Unknown plan"}), 400
    plan_row = CrmPlan.query.filter_by(code=code, is_active=True).first()
    if not plan_row or not plan_row.razorpay_plan_id:
        return jsonify({"message": "This plan is not available for online payment yet."}), 503
    tenant = db.session.get(Tenant, current_tenant_id())
    if tenant.subscription_status in {"active", "past_due"}:
        return jsonify({"message": "Cancel your current plan before choosing another."}), 409
    user = current_user()
    try:
        customer = razorpay_service.create_customer(tenant.name, user.email)
        sub = razorpay_service.create_subscription(
            plan_row.razorpay_plan_id, customer["id"], {"product": "crm", "tenant_id": str(tenant.id), "plan_code": code},
        )
    except razorpay_service.RazorpayError as exc:
        return jsonify({"message": str(exc)}), 502
    db.session.add(CrmSubscription(
        tenant_id=tenant.id, plan_code=code, razorpay_subscription_id=sub["id"],
        razorpay_customer_id=customer["id"], status=sub.get("status", "created"),
    ))
    log_activity(user.id, "billing_checkout_started", "subscription", None, code)
    db.session.commit()
    return jsonify({"razorpay_subscription_id": sub["id"], "razorpay_key_id": razorpay_service.key_id(), "plan_code": code})


@bp.post("/cancel")
@admin_required
def cancel():
    sub = CrmSubscription.query.filter(
        CrmSubscription.tenant_id == current_tenant_id(), CrmSubscription.status.in_(["active", "authenticated", "pending"]),
    ).order_by(CrmSubscription.id.desc()).first()
    if not sub:
        return jsonify({"message": "No active subscription to cancel."}), 404
    try:
        razorpay_service.cancel_subscription(sub.razorpay_subscription_id)
    except razorpay_service.RazorpayError as exc:
        return jsonify({"message": str(exc)}), 502
    log_activity(current_user().id, "billing_cancel_requested", "subscription", None, sub.plan_code)
    db.session.commit()
    return jsonify({"message": "Your plan will end at the close of the current billing period."})


@bp.post("/webhook")
def webhook():
    raw = request.get_data()
    if not razorpay_service.verify_webhook(raw, request.headers.get("X-Razorpay-Signature", "")):
        return jsonify({"message": "Invalid signature"}), 403
    event = json.loads(raw or b"{}")
    event_id = request.headers.get("X-Razorpay-Event-Id") or event.get("id") or ""
    entity = ((event.get("payload") or {}).get("subscription") or {}).get("entity") or {}
    if not event_id or not entity.get("id"):
        return jsonify({"status": "ignored"})
    try:
        db.session.add(CrmPaymentEvent(event_id=event_id, event_type=event.get("event", "")))
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"status": "duplicate"})
    sub = CrmSubscription.query.filter_by(razorpay_subscription_id=entity["id"]).first()
    if not sub:
        db.session.commit()
        return jsonify({"status": "unknown_subscription"})
    status = entity.get("status", "")
    sub.status = status
    period_end = datetime.utcfromtimestamp(entity["current_end"]) if entity.get("current_end") else None
    sub.current_period_end = period_end
    tenant = db.session.get(Tenant, sub.tenant_id)
    if status in _GRANTS_PLAN:
        tenant.plan_code = sub.plan_code
        tenant.subscription_status = "active"
        tenant.current_period_end = period_end
    elif status in _STATUS and tenant.plan_code == sub.plan_code:
        other_active = CrmSubscription.query.filter(
            CrmSubscription.tenant_id == tenant.id, CrmSubscription.status == "active", CrmSubscription.id != sub.id,
        ).first()
        if not other_active:
            tenant.subscription_status = _STATUS[status]
    db.session.add_all([sub, tenant])
    db.session.commit()
    current_app.logger.info("CRM billing webhook %s -> tenant %s %s", event.get("event"), tenant.id, tenant.subscription_status)
    return jsonify({"status": "processed"})
