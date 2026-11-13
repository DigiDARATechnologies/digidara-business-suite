"""Plan & Billing: plans, current subscription + usage, Razorpay checkout,
cancel, and the payment webhook. Also registers the app-wide plan check."""
import json
from datetime import datetime, timedelta
from functools import wraps

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Tenant, User
from models.billing import CrmPaymentEvent, CrmPaymentPageIntent, CrmPlan, CrmPlanVariant, CrmSubscription
from routes.utils import admin_required, current_tenant_id, current_user, log_activity, login_required
from services import plan_service, razorpay_service
from services.billing_usage_service import month_summary
from services.notification_service import notify_all_active_users
from services.account_capacity_service import capacity_snapshot
from services.entitlement_service import get_effective_entitlements, get_usage
from services.usage_meter_service import usage_summary
from services.subscription_catalog import PLAN_DEFINITIONS, public_plan

bp = Blueprint("billing", __name__, url_prefix="/api/billing")

# Razorpay status -> workspace subscription_status
_GRANTS_PLAN = {"active"}
_STATUS = {"pending": "past_due", "halted": "halted", "cancelled": "cancelled", "completed": "cancelled", "expired": "expired"}


def information_only_billing(fn):
    """Retain historical handlers without permitting new payment mutations."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        return jsonify({
            "message": "Online checkout and employee license purchases are not available. Contact an authorized administrator for subscription changes.",
            "code": "ADMINISTRATIVE_PLAN_ASSIGNMENT_REQUIRED",
        }), 410
    return wrapper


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
        "campaigns", "ai_scoring", "ai_followups", "voice_webhooks", "ai_chat", "custom_roles", "support",
    )}


@bp.get("/plans")
@login_required
def plans():
    return jsonify({"plans": [public_plan(plan) for plan in PLAN_DEFINITIONS], "gst_note": "Prices exclude GST.", "online_payment": False})


@bp.get("/subscription")
@login_required
def subscription():
    tenant = db.session.get(Tenant, current_tenant_id())
    current = plan_service.state(tenant)
    effective = get_effective_entitlements(tenant)
    return jsonify({
        "status": current["status"],
        "plan_code": current["plan_code"],
        "read_only": current["read_only"],
        "period_end": current["period_end"].isoformat() if current["period_end"] else None,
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
        "online_payment": False,
        "online_payment_message": "Subscription changes require authorized administrative assignment.",
        "test_upgrade_enabled": False,
        "extra_user_count": 0,
        "extra_user_price_paise": None,
        "seat_added_at": None,
        "provider_usage": month_summary(tenant.id),
    })


@bp.post("/test-upgrade")
@admin_required
@information_only_billing
def test_upgrade():
    """Temporarily enable Premium for an explicitly configured test server."""
    if not razorpay_service.test_upgrade_enabled():
        return jsonify({"message": "Testing upgrades are disabled on this server."}), 403
    payload = request.get_json(silent=True) or {}
    if payload.get("plan_code") != "premium":
        return jsonify({"message": "Only Premium test access is supported."}), 400
    tenant = db.session.get(Tenant, current_tenant_id())
    tenant.plan_code = "premium"
    tenant.subscription_status = "testing"
    tenant.current_period_end = None
    tenant.extra_user_count = 0
    log_activity(current_user().id, "billing_test_premium_enabled", "subscription", None, "premium")
    db.session.commit()
    return jsonify({
        "message": "Premium test access is enabled. It will be disabled automatically when Razorpay is configured.",
        "plan_code": "premium",
        "status": "testing",
    })


@bp.post("/payment-page-intent")
@admin_required
@information_only_billing
def payment_page_intent():
    """Create a plan-specific Razorpay checkout and remember its workspace intent."""
    if not razorpay_service.checkout_ready():
        return jsonify({"message": razorpay_service.checkout_unavailable_reason()}), 503
    payload = request.get_json(silent=True) or {}
    code = str(payload.get("plan_code") or "").strip().lower()
    if code not in plan_service.PLANS:
        return jsonify({"message": "Unknown plan"}), 400
    try:
        extra_users = int(payload.get("extra_users") or 0)
    except (TypeError, ValueError):
        return jsonify({"message": "Extra users must be a whole number"}), 400
    if extra_users < 0 or extra_users > 100:
        return jsonify({"message": "Extra users must be between 0 and 100"}), 400

    tenant = db.session.get(Tenant, current_tenant_id())
    user = current_user()
    email = str(user.email or "").strip().lower()
    CrmPaymentPageIntent.query.filter_by(tenant_id=tenant.id, status="pending").update(
        {"status": "superseded"}, synchronize_session=False,
    )
    intent = CrmPaymentPageIntent(
        tenant_id=tenant.id,
        user_id=user.id,
        email=email,
        plan_code=code,
        extra_user_count=extra_users,
    )
    db.session.add(intent)
    db.session.flush()
    amount_paise = razorpay_service.checkout_amount_paise(plan_service.PLANS[code]["price_paise"], code)
    callback_url = (
        f"{current_app.config['CRM_FRONTEND_URL'].rstrip('/')}/settings"
        f"?tab=billing&upgrade_plan={code}"
    )
    try:
        payment_link = razorpay_service.create_payment_link(
            amount_paise=amount_paise,
            reference_id=f"crm-{tenant.id}-{intent.id}",
            description=f"DigiDARA AI Powered CRM {plan_service.PLANS[code]['name']} plan",
            customer_name=user.name or tenant.name,
            customer_email=email,
            customer_contact=str(user.phone or "").strip() or None,
            callback_url=callback_url,
            notes={
                "product": "crm",
                "tenant_id": str(tenant.id),
                "crm_payment_intent_id": str(intent.id),
                "plan_code": code,
                "extra_user_count": str(extra_users),
            },
        )
    except razorpay_service.RazorpayError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 502
    log_activity(user.id, "billing_payment_page_started", "payment_page_intent", None, code)
    db.session.commit()
    return jsonify({
        "intent_id": intent.id,
        "email": email,
        "plan_code": code,
        "amount_paise": amount_paise,
        "payment_url": payment_link["short_url"],
    })


@bp.post("/claim-recent-payment")
@admin_required
@information_only_billing
def claim_recent_payment():
    """Recover a captured Payment Link purchase after Razorpay redirects back."""
    payload = request.get_json(silent=True) or {}
    code = str(payload.get("plan_code") or "").strip().lower()
    payment_id = str(payload.get("payment_id") or "").strip()
    if code not in plan_service.PLANS:
        return jsonify({"message": "Unknown plan"}), 400
    tenant = db.session.get(Tenant, current_tenant_id())
    user = current_user()
    email = str(user.email or "").strip().lower()
    intent = None
    matched_intents = {}
    try:
        if payment_id:
            payment = razorpay_service.fetch_payment(payment_id)
            payments = [payment]
        else:
            now = datetime.utcnow()
            payments = razorpay_service.list_payments(
                int((now - timedelta(days=2)).timestamp()), int(now.timestamp()) + 60,
            )
    except razorpay_service.RazorpayError as exc:
        return jsonify({"message": str(exc)}), 502
    expected_amount = razorpay_service.checkout_amount_paise(plan_service.PLANS[code]["price_paise"], code)
    claimed_ids = {
        row[0] for row in db.session.query(CrmPaymentPageIntent.razorpay_payment_id).filter(
            CrmPaymentPageIntent.razorpay_payment_id.isnot(None),
        ).all()
    }
    matches = []
    for payment in payments:
        notes = payment.get("notes") if isinstance(payment.get("notes"), dict) else {}
        note_tenant_id = str(notes.get("tenant_id") or "").strip()
        note_plan_code = str(notes.get("plan_code") or "").strip().lower()
        note_intent_id = str(notes.get("crm_payment_intent_id") or "").strip()
        notes_match = note_tenant_id == str(tenant.id) and note_plan_code == code
        email_matches = str(payment.get("email") or "").strip().lower() == email
        if (
            payment.get("status") == "captured"
            and str(payment.get("currency") or "INR").upper() == "INR"
            and int(payment.get("amount") or 0) == expected_amount
            and payment.get("id") not in claimed_ids
            and (notes_match or email_matches)
        ):
            if notes_match and note_intent_id.isdigit():
                candidate = db.session.get(CrmPaymentPageIntent, int(note_intent_id))
                if not candidate or candidate.tenant_id != tenant.id or candidate.plan_code != code:
                    continue
                matched_intents[str(payment.get("id") or "")] = candidate
            matches.append(payment)
    if not matches:
        return jsonify({"message": "No matching captured Razorpay payment was found for this workspace and plan."}), 404
    payment = max(matches, key=lambda row: int(row.get("created_at") or 0))
    intent = matched_intents.get(str(payment.get("id") or ""))
    if intent is None:
        CrmPaymentPageIntent.query.filter_by(tenant_id=tenant.id, status="pending").update(
            {"status": "superseded"}, synchronize_session=False,
        )
        intent = CrmPaymentPageIntent(
            tenant_id=tenant.id, user_id=user.id, email=email, plan_code=code, status="pending",
        )
        db.session.add(intent)
        db.session.flush()
    elif intent.status != "pending":
        return jsonify({"message": "This payment link is no longer awaiting payment."}), 409
    _activate_payment_page_intent(intent, payment)
    log_activity(user.id, "billing_payment_page_reconciled", "payment_page_intent", intent.id, code)
    db.session.commit()
    return jsonify({
        "message": f"Payment verified. Your workspace is now on the {plan_service.PLANS[code]['name']} plan.",
        "plan_code": code,
        "status": "active",
    })


@bp.post("/checkout")
@admin_required
@information_only_billing
def checkout():
    if not razorpay_service.checkout_ready():
        return jsonify({"message": razorpay_service.CHECKOUT_CLOSED_MESSAGE}), 503
    payload = request.get_json(silent=True) or {}
    code = payload.get("plan_code")
    if code not in plan_service.PLANS:
        return jsonify({"message": "Unknown plan"}), 400
    try:
        extra_users = int(payload.get("extra_users") or 0)
    except (TypeError, ValueError):
        return jsonify({"message": "Extra users must be a whole number"}), 400
    if extra_users < 0 or extra_users > 100:
        return jsonify({"message": "Extra users must be between 0 and 100"}), 400
    plan_row = CrmPlan.query.filter_by(code=code, is_active=True).first()
    if not plan_row:
        return jsonify({"message": "This plan is not available for online payment yet."}), 503
    tenant = db.session.get(Tenant, current_tenant_id())
    if tenant.subscription_status in {"active", "past_due"}:
        return jsonify({"message": "Cancel your current plan before choosing another."}), 409
    user = current_user()
    try:
        razorpay_plan_id = plan_row.razorpay_plan_id
        if extra_users:
            catalog = plan_service.PLANS[code]
            price_paise = catalog["price_paise"] + extra_users * catalog["extra_user_paise"]
            provider_price_paise = razorpay_service.checkout_amount_paise(price_paise, code)
            variant = CrmPlanVariant.query.filter_by(
                plan_code=code, extra_user_count=extra_users, price_paise=provider_price_paise,
            ).first()
            if not variant:
                created_plan = razorpay_service.create_plan(
                    f"{code}-plus-{extra_users}-users", f"{catalog['name']} + {extra_users} extra users", price_paise,
                )
                variant = CrmPlanVariant(
                    plan_code=code, extra_user_count=extra_users, price_paise=provider_price_paise,
                    razorpay_plan_id=created_plan["id"],
                )
                db.session.add(variant)
                db.session.commit()
            razorpay_plan_id = variant.razorpay_plan_id
        if not razorpay_plan_id:
            return jsonify({"message": "This plan is not available for online payment yet."}), 503
        remote_plan = razorpay_service._call("GET", f"/plans/{razorpay_plan_id}")
        catalog = plan_service.PLANS[code]
        expected_total = razorpay_service.checkout_amount_paise(catalog["price_paise"] + extra_users * catalog["extra_user_paise"], code)
        if (remote_plan.get("period") != "monthly" or remote_plan.get("interval") != 1
                or (remote_plan.get("item") or {}).get("currency") != "INR"
                or (remote_plan.get("item") or {}).get("amount") != expected_total):
            return jsonify({"message": "Subscription price configuration needs review."}), 409
        pending = CrmSubscription.query.filter_by(tenant_id=tenant.id, status="created", plan_code=code, extra_user_count=extra_users).order_by(CrmSubscription.id.desc()).first()
        if pending and pending.razorpay_subscription_id:
            try:
                remote = razorpay_service._call("GET", f"/subscriptions/{pending.razorpay_subscription_id}")
            except razorpay_service.RazorpayError:
                return jsonify({"message": "An older checkout needs review. Contact support before retrying."}), 409
            if remote.get("status") == "created" and remote.get("plan_id") == razorpay_plan_id and remote.get("paid_count") == 0:
                return jsonify({"razorpay_subscription_id": remote["id"], "razorpay_key_id": razorpay_service.key_id(), "plan_code": code, "extra_user_count": extra_users})
            if remote.get("status") not in ("cancelled", "expired", "completed"):
                return jsonify({"message": "An existing subscription is awaiting confirmation. Refresh billing."}), 409
        customer = razorpay_service.create_customer(tenant.name, user.email)
        sub = razorpay_service.create_subscription(
            razorpay_plan_id, customer["id"], {
                "product": "crm", "tenant_id": str(tenant.id), "plan_code": code,
                "extra_user_count": str(extra_users),
            },
        )
    except razorpay_service.RazorpayError as exc:
        return jsonify({"message": str(exc)}), 502
    db.session.add(CrmSubscription(
        tenant_id=tenant.id, plan_code=code, razorpay_subscription_id=sub["id"],
        razorpay_customer_id=customer["id"], status=sub.get("status", "created"),
        extra_user_count=extra_users,
    ))
    log_activity(user.id, "billing_checkout_started", "subscription", None, code)
    db.session.commit()
    return jsonify({"razorpay_subscription_id": sub["id"], "razorpay_key_id": razorpay_service.key_id(),
                    "plan_code": code, "extra_user_count": extra_users})


@bp.post("/upgrade")
@admin_required
@information_only_billing
def upgrade():
    """Upgrade an existing paid subscription without cancelling CRM access."""
    if not razorpay_service.checkout_ready():
        return jsonify({"message": razorpay_service.CHECKOUT_CLOSED_MESSAGE}), 503
    payload = request.get_json(silent=True) or {}
    code = payload.get("plan_code")
    if code not in plan_service.PLANS:
        return jsonify({"message": "Unknown plan"}), 400
    try:
        extra_users = int(payload.get("extra_users") or 0)
    except (TypeError, ValueError):
        return jsonify({"message": "Extra users must be a whole number"}), 400
    if extra_users < 0 or extra_users > 100:
        return jsonify({"message": "Extra users must be between 0 and 100"}), 400

    tenant = db.session.get(Tenant, current_tenant_id())
    current = plan_service.state(tenant)
    order = {plan["code"]: plan["sort_order"] for plan in plan_service.PLAN_CATALOG}
    if current["status"] not in {"active", "past_due"}:
        return jsonify({"message": "Only an active paid subscription can be upgraded."}), 409
    if order.get(code, 0) <= order.get(current["plan_code"], 0):
        return jsonify({"message": "Choose a plan above your current plan."}), 409

    subscription_row = CrmSubscription.query.filter(
        CrmSubscription.tenant_id == tenant.id,
        CrmSubscription.status.in_(["active", "authenticated", "pending"]),
    ).order_by(CrmSubscription.id.desc()).first()
    if not subscription_row or not subscription_row.razorpay_subscription_id:
        return jsonify({"message": "The active subscription could not be found. Contact support before upgrading."}), 409

    plan_row = CrmPlan.query.filter_by(code=code, is_active=True).first()
    if not plan_row:
        return jsonify({"message": "This plan is not available for online payment yet."}), 503
    razorpay_plan_id = plan_row.razorpay_plan_id
    if extra_users:
        catalog = plan_service.PLANS[code]
        price_paise = catalog["price_paise"] + extra_users * catalog["extra_user_paise"]
        provider_price_paise = razorpay_service.checkout_amount_paise(price_paise, code)
        variant = CrmPlanVariant.query.filter_by(
            plan_code=code, extra_user_count=extra_users, price_paise=provider_price_paise,
        ).first()
        if not variant:
            try:
                created_plan = razorpay_service.create_plan(
                    f"{code}-plus-{extra_users}-users", f"{catalog['name']} + {extra_users} extra users", price_paise,
                )
            except razorpay_service.RazorpayError as exc:
                return jsonify({"message": str(exc)}), 502
            variant = CrmPlanVariant(
                plan_code=code, extra_user_count=extra_users, price_paise=provider_price_paise,
                razorpay_plan_id=created_plan["id"],
            )
            db.session.add(variant)
            db.session.flush()
        razorpay_plan_id = variant.razorpay_plan_id
    if not razorpay_plan_id:
        return jsonify({"message": "This plan is not available for online payment yet."}), 503

    try:
        changed = razorpay_service.update_subscription(subscription_row.razorpay_subscription_id, razorpay_plan_id)
    except razorpay_service.RazorpayError as exc:
        return jsonify({"message": str(exc)}), 502

    remote_status = changed.get("status") or subscription_row.status
    period_end = datetime.utcfromtimestamp(changed["current_end"]) if changed.get("current_end") else tenant.current_period_end
    subscription_row.plan_code = code
    subscription_row.extra_user_count = extra_users
    subscription_row.status = remote_status
    subscription_row.current_period_end = period_end
    tenant.plan_code = code
    tenant.subscription_status = "active" if remote_status in _GRANTS_PLAN else _STATUS.get(remote_status, tenant.subscription_status)
    tenant.current_period_end = period_end
    tenant.extra_user_count = extra_users
    log_activity(current_user().id, "billing_plan_upgraded", "subscription", subscription_row.id, code)
    db.session.add_all([subscription_row, tenant])
    db.session.commit()
    return jsonify({
        "message": f"Your workspace is now on the {plan_service.PLANS[code]['name']} plan.",
        "plan_code": code,
        "status": tenant.subscription_status,
    })


@bp.post("/seats")
@admin_required
@information_only_billing
def add_seats():
    """Add recurring employee seats to the current paid subscription."""
    if not razorpay_service.checkout_ready():
        return jsonify({"message": razorpay_service.CHECKOUT_CLOSED_MESSAGE}), 503
    payload = request.get_json(silent=True) or {}
    try:
        additional_users = int(payload.get("additional_users") or 0)
    except (TypeError, ValueError):
        return jsonify({"message": "Additional users must be a whole number"}), 400
    if additional_users < 1 or additional_users > 100:
        return jsonify({"message": "You can add between 1 and 100 users at a time"}), 400

    tenant = db.session.get(Tenant, current_tenant_id())
    current = plan_service.state(tenant)
    if current["status"] not in {"active", "past_due"}:
        return jsonify({"message": "Employee seats can be added only to an active paid plan."}), 409
    code = current["plan_code"]
    total_extra_users = max(0, int(getattr(tenant, "extra_user_count", 0) or 0)) + additional_users
    if total_extra_users > 100:
        return jsonify({"message": "A plan can have at most 100 extra users"}), 400

    subscription_row = CrmSubscription.query.filter(
        CrmSubscription.tenant_id == tenant.id,
        CrmSubscription.status.in_(["active", "authenticated", "pending"]),
    ).order_by(CrmSubscription.id.desc()).first()
    if not subscription_row or not subscription_row.razorpay_subscription_id:
        return jsonify({"message": "The active subscription could not be found. Contact support before adding users."}), 409

    catalog = plan_service.PLANS[code]
    price_paise = catalog["price_paise"] + total_extra_users * catalog["extra_user_paise"]
    provider_price_paise = razorpay_service.checkout_amount_paise(price_paise, code)
    variant = CrmPlanVariant.query.filter_by(
        plan_code=code, extra_user_count=total_extra_users, price_paise=provider_price_paise,
    ).first()
    try:
        if not variant:
            created_plan = razorpay_service.create_plan(
                f"{code}-plus-{total_extra_users}-users",
                f"{catalog['name']} + {total_extra_users} extra users",
                price_paise,
            )
            variant = CrmPlanVariant(
                plan_code=code, extra_user_count=total_extra_users, price_paise=provider_price_paise,
                razorpay_plan_id=created_plan["id"],
            )
            db.session.add(variant)
            db.session.flush()
        changed = razorpay_service.update_subscription(
            subscription_row.razorpay_subscription_id, variant.razorpay_plan_id,
        )
    except razorpay_service.RazorpayError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 502

    remote_status = changed.get("status") or subscription_row.status
    period_end = datetime.utcfromtimestamp(changed["current_end"]) if changed.get("current_end") else tenant.current_period_end
    subscription_row.extra_user_count = total_extra_users
    subscription_row.status = remote_status
    subscription_row.current_period_end = period_end
    tenant.extra_user_count = total_extra_users
    tenant.current_period_end = period_end
    tenant.subscription_status = "active" if remote_status in _GRANTS_PLAN else _STATUS.get(remote_status, tenant.subscription_status)
    log_activity(current_user().id, "billing_employee_seats_added", "subscription", subscription_row.id, str(additional_users))
    renewal_text = period_end.strftime("%d %b %Y") if period_end else "your next monthly billing date"
    notify_all_active_users(
        tenant.id,
        "billing_renewal",
        "Employee seats added",
        f"{additional_users} CRM license{'s were' if additional_users != 1 else ' was'} added at "
        f"₹{catalog['extra_user_paise'] // 100:,} per license/month. "
        f"The workspace now has {catalog['users'] + total_extra_users} seats and renews on {renewal_text}.",
    )
    db.session.add_all([subscription_row, tenant])
    db.session.commit()
    return jsonify({
        "message": f"{additional_users} employee seat{'s' if additional_users != 1 else ''} added successfully.",
        "extra_user_count": total_extra_users,
        "user_limit": catalog["users"] + total_extra_users,
        "seat_added_at": datetime.utcnow().isoformat(),
        "renewal_date": period_end.isoformat() if period_end else None,
    })


@bp.post("/cancel")
@admin_required
@information_only_billing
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
    payload = event.get("payload") or {}
    subscription_entity = (payload.get("subscription") or {}).get("entity") or {}
    payment_entity = (payload.get("payment") or {}).get("entity") or {}
    if not event_id or not (subscription_entity.get("id") or payment_entity.get("id")):
        return jsonify({"status": "ignored"})
    try:
        db.session.add(CrmPaymentEvent(event_id=event_id, event_type=event.get("event", "")))
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"status": "duplicate"})
    if payment_entity and event.get("event") == "payment.captured":
        return _process_payment_page_capture(event, payment_entity)

    if not subscription_entity:
        db.session.commit()
        return jsonify({"status": "ignored"})

    entity = subscription_entity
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
        # Access requires a captured recurring charge, not mandate authorisation.
        expected = razorpay_service.checkout_amount_paise(
            plan_service.PLANS[sub.plan_code]["price_paise"] + max(0, int(sub.extra_user_count or 0)) * plan_service.PLANS[sub.plan_code]["extra_user_paise"], sub.plan_code)
        if (event.get("event") != "subscription.charged" or not period_end
                or payment_entity.get("status") != "captured" or payment_entity.get("currency") != "INR"
                or payment_entity.get("amount") != expected or not payment_entity.get("id")):
            db.session.commit()
            return jsonify({"status": "awaiting_verified_payment"})
        if tenant.current_period_end and period_end < tenant.current_period_end:
            db.session.commit()
            return jsonify({"status": "stale"})
        tenant.plan_code = sub.plan_code
        tenant.subscription_status = "active"
        tenant.current_period_end = period_end
        tenant.extra_user_count = max(0, int(sub.extra_user_count or 0))
        if event.get("event") == "subscription.charged" and sub.extra_user_count > 0:
            renewal_text = period_end.strftime("%d %b %Y") if period_end else "the next billing cycle"
            notify_all_active_users(
                tenant.id,
                "billing_renewal",
                "Employee seats renewed",
                f"{sub.extra_user_count} additional employee seat{'s' if sub.extra_user_count != 1 else ''} "
                f"at ₹{plan_service.PLANS[sub.plan_code]['extra_user_paise'] // 100:,} per license/month "
                f"renewed successfully. Next renewal: {renewal_text}.",
            )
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
