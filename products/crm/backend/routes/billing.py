"""Plan & Billing: plans, current subscription + usage, Razorpay monthly
autopay (subscribe / change / verify / cancel), billing details and the
Razorpay webhook. Also registers the app-wide plan and access check.

Every billing action is admin-only and takes the workspace from the session,
never from the request body. The browser only sends a plan code; amounts and
Razorpay plan IDs are decided on the server (services/billing_config.py).
"""
import re
from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from extensions import db
from models import Tenant, User
from models.billing import CrmPaymentPageIntent, CrmSubscription
from routes.utils import admin_required, current_tenant_id, current_user, log_activity, login_required
from services import autopay_service, billing_config, plan_service, razorpay_service
from services.billing_usage_service import month_summary
from services.account_capacity_service import capacity_snapshot
from services.entitlement_service import get_effective_entitlements, get_usage
from services.usage_meter_service import usage_summary
from services.subscription_catalog import PLAN_DEFINITIONS, public_plan

bp = Blueprint("billing", __name__, url_prefix="/api/billing")
# Same handler at the spec'd path; /api/billing/webhook keeps working as today.
razorpay_bp = Blueprint("razorpay", __name__, url_prefix="/api/razorpay")

WEBHOOK_ENDPOINTS = {"billing.webhook", "razorpay.webhook"}
GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


@bp.before_app_request
def _enforce_plan():
    """One place for every plan limit and the access phases
    (services/plan_service.ENDPOINT_RULES, services/billing_access)."""
    if not request.path.startswith("/api/") or request.endpoint is None or request.endpoint in WEBHOOK_ENDPOINTS:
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


def _error(exc: autopay_service.BillingError):
    return jsonify({"message": str(exc), "code": exc.code}), exc.status_code


def _tenant() -> Tenant:
    return db.session.get(Tenant, current_tenant_id())


@bp.get("/plans")
@login_required
def plans():
    return jsonify({
        "plans": [{**public_plan(plan), "price": billing_config.price_card(plan["code"])} for plan in PLAN_DEFINITIONS],
        "gst_note": "Prices exclude GST (18%).",
        "online_payment": billing_config.configured(),
    })


@bp.get("/subscription")
@login_required
def subscription():
    """Workspace plan/limits/usage for every signed-in user (drives the UI gates)."""
    tenant = _tenant()
    current = plan_service.state(tenant)
    effective = get_effective_entitlements(tenant)
    access = current["access"]
    return jsonify({
        "status": current["status"],
        "plan_code": current["plan_code"],
        "read_only": current["read_only"],
        "locked": current["locked"],
        "access_phase": access["phase"],
        "banner": autopay_service.banner(tenant, access),
        "period_end": current["period_end"].isoformat() if current["period_end"] else None,
        "trial_ends_at": tenant.trial_ends_at.isoformat() if tenant.trial_ends_at else None,
        "catalogue_version": effective["catalogue_version"],
        "compatibility_mode": effective["compatibility_mode"],
        "features": effective.get("features"),
        "limits": effective.get("limits") or current["limits"],
        "usage": {
            **plan_service.usage(tenant.id),
            "records": get_usage(tenant, "records"),
            "storage_bytes": get_usage(tenant, "storage_bytes"),
            "branches": get_usage(tenant, "branches"),
            "ai_credits": usage_summary(tenant.id, "ai_credits"),
            "campaign_contacts": usage_summary(tenant.id, "campaign_contacts"),
        },
        "capacity": capacity_snapshot(tenant.id),
        "online_payment": billing_config.configured(),
        "provider_usage": month_summary(tenant.id),
    })


@bp.get("/status")
@admin_required
def status():
    return jsonify(autopay_service.status(_tenant()))


@bp.get("/preview")
@admin_required
def preview():
    plan = str(request.args.get("plan") or "").strip().lower()
    try:
        return jsonify(autopay_service.preview(_tenant(), plan, billing_config.DEFAULT_CYCLE))
    except autopay_service.BillingError as exc:
        return _error(exc)


@bp.post("/subscribe")
@admin_required
def subscribe():
    payload = request.get_json(silent=True) or {}
    plan = str(payload.get("plan") or "").strip().lower()
    tenant = _tenant()
    user = current_user()
    try:
        result = autopay_service.subscribe(tenant, user, plan, billing_config.DEFAULT_CYCLE)
    except autopay_service.BillingError as exc:
        db.session.rollback()
        return _error(exc)
    log_activity(user.id, "billing_subscribe_started", "subscription", None, plan)
    db.session.commit()
    return jsonify(result)


@bp.post("/verify")
@admin_required
def verify():
    payload = request.get_json(silent=True) or {}
    tenant = _tenant()
    try:
        row = autopay_service.verify(
            tenant,
            str(payload.get("razorpay_payment_id") or "").strip(),
            str(payload.get("razorpay_subscription_id") or "").strip(),
            str(payload.get("razorpay_signature") or "").strip(),
        )
    except autopay_service.BillingError as exc:
        db.session.rollback()
        return _error(exc)
    log_activity(current_user().id, "billing_autopay_authorised", "subscription", row.id, row.plan_code)
    db.session.commit()
    return jsonify({"message": "Autopay is set up.", "status": row.status, "plan": row.plan_code})


@bp.post("/cancel")
@admin_required
def cancel():
    tenant = _tenant()
    try:
        result = autopay_service.cancel(tenant)
    except autopay_service.BillingError as exc:
        db.session.rollback()
        return _error(exc)
    log_activity(current_user().id, "billing_autopay_turned_off", "subscription", None, tenant.plan_code)
    db.session.commit()
    if result["immediately"]:
        message = "Autopay is turned off. No payment will be taken."
    elif result["ends_at"]:
        message = f"Autopay is turned off. Your plan stays active until {datetime.fromisoformat(result['ends_at']):%d %b %Y}."
    else:
        message = "Autopay is turned off. Your plan stays active until the end of the paid period."
    return jsonify({"message": message, **result})


@bp.get("/details")
@admin_required
def get_details():
    tenant = _tenant()
    return jsonify({"gstin": tenant.billing_gstin, "legal_name": tenant.billing_legal_name, "state": tenant.billing_state})


@bp.put("/details")
@admin_required
def update_details():
    """Optional customer GST details, kept for the phase-2 GST invoice."""
    payload = request.get_json(silent=True) or {}
    gstin = str(payload.get("gstin") or "").strip().upper()
    legal_name = " ".join(str(payload.get("legal_name") or "").split())
    state = " ".join(str(payload.get("state") or "").split())
    if gstin and not GSTIN_PATTERN.match(gstin):
        return jsonify({"message": "Enter a valid 15-character GSTIN or leave it empty."}), 400
    if len(legal_name) > 190 or len(state) > 60:
        return jsonify({"message": "Legal name or state is too long."}), 400
    tenant = _tenant()
    tenant.billing_gstin = gstin or None
    tenant.billing_legal_name = legal_name or None
    tenant.billing_state = state or None
    log_activity(current_user().id, "billing_details_updated", "tenant", tenant.id, None)
    db.session.commit()
    return jsonify({"message": "Billing details saved.", "gstin": tenant.billing_gstin,
                    "legal_name": tenant.billing_legal_name, "state": tenant.billing_state})


def _webhook():
    raw = request.get_data(cache=True)
    body, code = autopay_service.receive_webhook(
        raw, request.headers.get("X-Razorpay-Signature", ""), request.headers.get("X-Razorpay-Event-Id"),
    )
    if body.get("status") == "payment_page":
        import json

        event = json.loads(raw or b"{}")
        payment_entity = ((event.get("payload") or {}).get("payment") or {}).get("entity") or {}
        return _process_payment_page_capture(event, payment_entity)
    return jsonify(body), code


@bp.post("/webhook")
def webhook():
    return _webhook()


@razorpay_bp.post("/webhook", endpoint="webhook")
def razorpay_webhook():
    return _webhook()


def _process_payment_page_capture(event, entity):
    email = str(entity.get("email") or "").strip().lower()
    payment_id = str(entity.get("id") or "").strip()
    if not payment_id:
        db.session.commit()
        return jsonify({"status": "unknown_payment_intent"})

    notes = entity.get("notes") if isinstance(entity.get("notes"), dict) else {}
    intent_id = str(notes.get("crm_payment_intent_id") or "").strip()
    intent = None
    if intent_id.isdigit():
        candidate = db.session.get(CrmPaymentPageIntent, int(intent_id))
        note_tenant_id = str(notes.get("tenant_id") or "").strip()
        note_plan_code = str(notes.get("plan_code") or "").strip().lower()
        if (
            candidate
            and candidate.status == "pending"
            and note_tenant_id == str(candidate.tenant_id)
            and note_plan_code == candidate.plan_code
        ):
            intent = candidate
    if not intent and email:
        intent = CrmPaymentPageIntent.query.filter_by(email=email, status="pending").order_by(
            CrmPaymentPageIntent.created_at.desc(), CrmPaymentPageIntent.id.desc(),
        ).first()
    if not intent:
        db.session.commit()
        return jsonify({"status": "unknown_payment_intent"})

    if CrmPaymentPageIntent.query.filter_by(razorpay_payment_id=payment_id).first():
        db.session.commit()
        return jsonify({"status": "duplicate_payment"})

    expected_amount = razorpay_service.checkout_amount_paise(
        plan_service.PLANS[intent.plan_code]["price_paise"], intent.plan_code,
    )
    actual_amount = int(entity.get("amount") or 0)
    currency = str(entity.get("currency") or "INR").upper()
    if entity.get("status") != "captured" or currency != "INR" or actual_amount != expected_amount:
        db.session.commit()
        current_app.logger.warning(
            "Rejected CRM payment %s for intent %s: expected INR %s, got %s %s",
            payment_id, intent.id, expected_amount, currency, actual_amount,
        )
        return jsonify({"status": "amount_mismatch"})

    tenant = _activate_payment_page_intent(intent, entity)
    db.session.commit()
    current_app.logger.info(
        "CRM payment page webhook %s -> tenant %s %s",
        event.get("event"), tenant.id, tenant.plan_code,
    )
    return jsonify({"status": "processed"})


def _activate_payment_page_intent(intent, entity):
    """Apply a verified captured payment to its recorded workspace choice."""
    payment_id = str(entity.get("id") or "").strip()

    now = datetime.utcnow()
    period_end = now + timedelta(days=30)
    tenant = db.session.get(Tenant, intent.tenant_id)
    subscription = CrmSubscription(
        tenant_id=tenant.id,
        plan_code=intent.plan_code,
        status="active",
        current_period_end=period_end,
        extra_user_count=max(0, int(intent.extra_user_count or 0)),
    )
    intent.status = "paid"
    intent.razorpay_payment_id = payment_id
    intent.amount_paise = int(entity.get("amount") or 0)
    intent.paid_at = now
    tenant.plan_code = intent.plan_code
    tenant.subscription_status = "active"
    tenant.current_period_end = period_end
    tenant.extra_user_count = subscription.extra_user_count
    db.session.add_all([intent, subscription, tenant])
    return tenant
