"""Razorpay monthly autopay: subscribe, change plan, verify, cancel, webhook
events and reconciliation.

Source of truth: Razorpay's signed webhooks (and the hourly reconcile job).
``crm_subscriptions`` mirrors each Razorpay subscription; the workspace's
plan, status and period are always *derived* from those rows by
``sync_tenant`` so every entry point (verify, webhook, reconcile) converges on
the same answer.

Legacy rows (``is_legacy``: everything that existed before autopay, or the old
``plan_TynyXfHvl6KA6d`` plan) keep their own stored price. This module never
PATCHes them and never reprices them. A legacy subscription is cancelled only
when the workspace admin asks for it (Turn off autopay) or after the admin's
replacement subscription has been authenticated.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Tenant
from models.billing import CrmBillingPayment, CrmPaymentEvent, CrmSubscription
from services import billing_access, billing_config, razorpay_service
from services.subscription_catalog import CATALOGUE_VERSION, PLANS as CATALOGUE

log = logging.getLogger(__name__)

LIVE_STATUSES = ("authenticated", "active", "pending", "halted")
PAYING_STATUSES = ("active", "pending", "halted")
FINAL_STATUSES = ("cancelled", "completed", "expired")
TENANT_STATUS = {"active": "active", "pending": "past_due", "halted": "halted"}
LEGACY_PRICE_PAISE = {"starter": 79_900, "pro": 249_900, "premium": 499_900}  # plan_service legacy catalogue
MIN_START_AT_LEAD = timedelta(minutes=10)


class BillingError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "BILLING_ERROR"):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


# --------------------------------------------------------------------------- helpers

def _now() -> datetime:
    return datetime.utcnow()


def _ts(value: Any) -> datetime | None:
    try:
        return datetime.utcfromtimestamp(int(value)) if value else None
    except (TypeError, ValueError, OverflowError):
        return None


def _notes(entity: dict[str, Any]) -> dict[str, Any]:
    notes = entity.get("notes")
    return notes if isinstance(notes, dict) else {}


def _payment_method(value: Any) -> str | None:
    value = str(value or "").strip().lower()
    if not value:
        return None
    if value in {"nach", "emandate", "e_mandate", "netbanking"}:
        return "emandate"
    if value in {"upi", "card"}:
        return value
    return value[:20]


def require_configured() -> None:
    if not billing_config.configured():
        raise BillingError("Billing is not configured. Please try again later.", 503, "BILLING_NOT_CONFIGURED")


def plan_name(code: str | None) -> str:
    if code in CATALOGUE:
        return CATALOGUE[code]["name"]
    return {"premium": "Legacy Premium", "starter": "Legacy Basic"}.get(code or "", (code or "CRM").title())


def is_legacy(row: CrmSubscription) -> bool:
    """Pre-autopay rows. Autopay rows always store the plan ID they were created with."""
    return bool(row.is_legacy) or not row.razorpay_plan_id or row.plan_code not in billing_config.PLAN_ORDER


def row_amount_paise(row: CrmSubscription) -> int | None:
    """Monthly amount for a row. Legacy rows use only their own stored values."""
    if row.amount_paise:
        return int(row.amount_paise)
    if is_legacy(row):
        base = LEGACY_PRICE_PAISE.get(row.plan_code)
        return base + billing_config.gst_paise(base) if base else None
    if row.plan_code in billing_config.PLAN_ORDER:
        return billing_config.total_paise(row.plan_code, row.cycle or billing_config.DEFAULT_CYCLE)
    return None


def is_upgrade(new_plan: str, current: CrmSubscription | None, tenant: Tenant) -> bool:
    if current is None:
        current_plan = tenant.plan_code
        if getattr(tenant, "entitlement_version", None) != CATALOGUE_VERSION:
            return True
        return billing_config.rank(new_plan) > billing_config.rank(current_plan)
    if is_legacy(current):
        old_amount = row_amount_paise(current) or 0
        return billing_config.total_paise(new_plan) > old_amount
    return billing_config.rank(new_plan) > billing_config.rank(current.plan_code)


def tenant_rows(tenant_id: int) -> list[CrmSubscription]:
    return (CrmSubscription.query
            .filter(CrmSubscription.tenant_id == tenant_id,
                    CrmSubscription.razorpay_subscription_id.isnot(None))
            .order_by(CrmSubscription.id.asc()).all())


def paying_row(tenant_id: int) -> CrmSubscription | None:
    rows = [row for row in tenant_rows(tenant_id) if row.status in PAYING_STATUSES]
    return rows[-1] if rows else None


def primary_row(tenant_id: int) -> CrmSubscription | None:
    """The subscription the workspace is paying with, else its authorised one."""
    rows = tenant_rows(tenant_id)
    paying = [row for row in rows if row.status in PAYING_STATUSES]
    if paying:
        return paying[-1]
    authenticated = [row for row in rows if row.status == "authenticated" and not row.replaces_subscription_id]
    return authenticated[-1] if authenticated else None


def replacement_for(row: CrmSubscription) -> CrmSubscription | None:
    return (CrmSubscription.query
            .filter(CrmSubscription.replaces_subscription_id == row.razorpay_subscription_id,
                    CrmSubscription.status.in_(LIVE_STATUSES))
            .order_by(CrmSubscription.id.desc()).first())


def _trial_active(tenant: Tenant, now: datetime) -> bool:
    ends = billing_access.trial_end(tenant)
    return tenant.subscription_status in {"trialing", "authenticated"} and bool(
        getattr(tenant, "trial_ends_at", None)) and ends is not None and now < ends


# --------------------------------------------------------------------------- derive workspace state

def sync_tenant(tenant: Tenant, now: datetime | None = None) -> None:
    """Derive the workspace plan/status/period from its autopay rows."""
    now = now or _now()
    if tenant.billing_exempt or tenant.subscription_status == "exempt":
        return
    rows = tenant_rows(tenant.id)
    if not rows:
        return  # trial, payment-page or administratively managed workspace
    live = [row for row in rows if row.status in LIVE_STATUSES]
    paying = [row for row in live if row.status in PAYING_STATUSES]
    replacements = [row for row in live if row.status == "authenticated" and row.replaces_subscription_id]
    fresh = [row for row in live if row.status == "authenticated" and not row.replaces_subscription_id]

    if paying:
        current = paying[-1]
        tenant.subscription_status = TENANT_STATUS[current.status]
        if current.current_period_end:
            tenant.current_period_end = current.current_period_end
        if current.status == "active":
            tenant.billing_issue_since = None
        else:
            tenant.billing_issue_since = tenant.billing_issue_since or current.pending_since or now
        if not is_legacy(current):
            tenant.entitlement_version = CATALOGUE_VERSION
            tenant.plan_code = current.plan_code
            tenant.extra_user_count = 0
        elif tenant.entitlement_version != CATALOGUE_VERSION:
            # Legacy behaviour, unchanged: the old plan code and paid seats.
            # Never applied to a catalogue-v2 workspace ("pro" means a
            # different plan there).
            tenant.plan_code = current.plan_code
            tenant.extra_user_count = max(0, int(current.extra_user_count or 0))
        upgrade = next((row for row in reversed(replacements)
                        if row.replaces_subscription_id == current.razorpay_subscription_id
                        and is_upgrade(row.plan_code, current, tenant)), None)
        if upgrade:
            # v1: unlock the higher plan as soon as its mandate is authorised.
            tenant.entitlement_version = CATALOGUE_VERSION
            tenant.plan_code = upgrade.plan_code
        return

    pending_start = (replacements or fresh)
    if pending_start:
        row = pending_start[-1]
        if _trial_active(tenant, now):
            tenant.subscription_status = "authenticated"  # keep trial features until it ends
            return
        if tenant.subscription_status != "authenticated":
            tenant.current_period_end = row.start_at if row.start_at and row.start_at > now else now
        tenant.subscription_status = "authenticated"
        tenant.entitlement_version = CATALOGUE_VERSION
        tenant.plan_code = row.plan_code
        tenant.billing_issue_since = None
        return

    if any(row.status in FINAL_STATUSES for row in rows) and tenant.subscription_status in {
            "active", "past_due", "halted", "authenticated"}:
        # Access continues until the last paid period ends, then the
        # read-only -> locked sequence applies.
        ended = [row.current_period_end for row in rows if row.current_period_end]
        tenant.subscription_status = "cancelled"
        tenant.current_period_end = max(ended) if ended else (tenant.current_period_end or now)


# --------------------------------------------------------------------------- Razorpay entity -> row

def apply_entity(row: CrmSubscription, entity: dict[str, Any], now: datetime | None = None) -> None:
    """Copy a Razorpay subscription entity onto its row (idempotent)."""
    now = now or _now()
    status = str(entity.get("status") or row.status or "").lower()
    if status:
        row.status = status
    current_start = _ts(entity.get("current_start"))
    current_end = _ts(entity.get("current_end"))
    if current_start:
        row.current_start = current_start
    if current_end:
        row.current_period_end = current_end
    if entity.get("start_at") and not row.start_at:
        row.start_at = _ts(entity.get("start_at"))
    method = _payment_method(entity.get("payment_method"))
    if method:
        row.payment_method = method

    remote_plan_id = entity.get("plan_id")
    if remote_plan_id in billing_config.LEGACY_RAZORPAY_PLAN_IDS or is_legacy(row):
        row.is_legacy = True
    if remote_plan_id and row.is_legacy:
        row.razorpay_plan_id = row.razorpay_plan_id or remote_plan_id  # record only, never reprice
    elif remote_plan_id and remote_plan_id != row.razorpay_plan_id:
        mapped = billing_config.plan_for_razorpay_id(remote_plan_id)
        if mapped:
            row.plan_code, row.cycle = mapped
            row.razorpay_plan_id = remote_plan_id
            row.amount_paise = billing_config.total_paise(*mapped)
    if row.scheduled_plan_code and row.scheduled_plan_code == row.plan_code:
        row.scheduled_plan_code = None
        row.scheduled_change_at = None

    if status in {"pending", "halted"}:
        row.pending_since = row.pending_since or now
    elif status == "active":
        row.pending_since = None
    if status == "cancelled":
        row.cancel_at_cycle_end = True


def _retire_replaced(row: CrmSubscription) -> None:
    """After a replacement is authorised, cancel the subscription it replaces."""
    if not row.replaces_subscription_id or row.status not in {"authenticated", "active"}:
        return
    old = CrmSubscription.query.filter_by(razorpay_subscription_id=row.replaces_subscription_id).first()
    if not old or old.tenant_id != row.tenant_id or old.cancel_at_cycle_end or old.status in FINAL_STATUSES:
        return
    immediately = old.status == "authenticated"  # never charged yet: nothing to keep
    try:
        razorpay_service.cancel_subscription(old.razorpay_subscription_id, cancel_at_cycle_end=not immediately)
    except razorpay_service.RazorpayError as exc:
        log.warning("Could not cancel replaced subscription %s yet (%s); reconcile will retry",
                    old.razorpay_subscription_id, exc)
        return
    old.cancel_at_cycle_end = True
    if immediately:
        old.status = "cancelled"
    elif not is_upgrade(row.plan_code, old, db.session.get(Tenant, row.tenant_id)):
        old.scheduled_plan_code = row.plan_code
        old.scheduled_change_at = old.current_period_end


def refresh_from_razorpay(row: CrmSubscription) -> None:
    entity = razorpay_service.fetch_subscription(row.razorpay_subscription_id)
    apply_entity(row, entity)


# --------------------------------------------------------------------------- subscribe / change

def _prefill(user: Any, tenant: Tenant) -> dict[str, str]:
    return {
        "name": str(getattr(user, "name", "") or tenant.name or "")[:80],
        "email": str(getattr(user, "email", "") or "")[:190],
        "contact": str(getattr(user, "phone", "") or "")[:20],
    }


def _checkout_payload(row: CrmSubscription, tenant: Tenant, user: Any, *, mode: str) -> dict[str, Any]:
    card = billing_config.price_card(row.plan_code, row.cycle)
    return {
        "mode": mode,
        "subscription_id": row.razorpay_subscription_id,
        "key_id": billing_config.key_id(),
        "prefill": _prefill(user, tenant),
        "plan": row.plan_code,
        "plan_name": card["name"],
        "cycle": row.cycle,
        "amount_display": f"{card['total_display']}/month",
        "starts_at": row.start_at.isoformat() if row.start_at else None,
    }


def _create_row(tenant: Tenant, plan: str, cycle: str, *, start_at: datetime | None,
                replaces: CrmSubscription | None) -> CrmSubscription:
    plan_id = billing_config.plan_id(plan, cycle)
    notes = {
        "app": "crm", "product": "crm",
        "workspace_id": str(tenant.id), "tenant_id": str(tenant.id),
        "plan": plan, "plan_code": plan, "cycle": cycle,
    }
    if replaces is not None:
        notes["replaces"] = replaces.razorpay_subscription_id
    remote = razorpay_service.create_subscription(
        plan_id, notes=notes, total_count=billing_config.SUBSCRIPTION_TOTAL_COUNT, start_at=start_at,
    )
    row = CrmSubscription(
        tenant_id=tenant.id, plan_code=plan, cycle=cycle, razorpay_plan_id=plan_id,
        razorpay_subscription_id=remote["id"], status=remote.get("status") or "created",
        amount_paise=billing_config.total_paise(plan, cycle), start_at=start_at,
        replaces_subscription_id=replaces.razorpay_subscription_id if replaces is not None else None,
        is_legacy=False, extra_user_count=0,
    )
    db.session.add(row)
    db.session.flush()
    return row


def _reusable_created_row(tenant: Tenant, plan: str, cycle: str,
                          replaces: CrmSubscription | None, now: datetime) -> CrmSubscription | None:
    row = (CrmSubscription.query
           .filter(CrmSubscription.tenant_id == tenant.id, CrmSubscription.status == "created",
                   CrmSubscription.plan_code == plan, CrmSubscription.cycle == cycle,
                   CrmSubscription.razorpay_plan_id == billing_config.plan_id(plan, cycle),
                   CrmSubscription.created_at >= now - timedelta(minutes=billing_config.DUPLICATE_REUSE_MINUTES))
           .order_by(CrmSubscription.id.desc()).first())
    if row is None:
        return None
    wanted = replaces.razorpay_subscription_id if replaces is not None else None
    return row if row.replaces_subscription_id == wanted else None


def preview(tenant: Tenant, plan: str, cycle: str = billing_config.DEFAULT_CYCLE,
            now: datetime | None = None) -> dict[str, Any]:
    """What subscribing to ``plan`` would do; shown in the confirm modal."""
    now = now or _now()
    if plan not in billing_config.PLAN_ORDER or cycle not in billing_config.OFFERED_CYCLES:
        raise BillingError("Choose a valid plan.")
    card = billing_config.price_card(plan, cycle)
    current = primary_row(tenant.id)
    result: dict[str, Any] = {"plan": plan, "plan_name": card["name"], "cycle": cycle, "price": card,
                              "was_display": None, "direction": "new", "starts": "now",
                              "starts_at": None, "mode": "checkout"}
    if current is None:
        if _trial_active(tenant, now):
            ends = billing_access.trial_end(tenant)
            if ends and ends - now > MIN_START_AT_LEAD:
                result.update(starts="trial_end", starts_at=ends.isoformat())
        return result
    old_amount = row_amount_paise(current)
    result["was_display"] = billing_config.rupees(old_amount) if old_amount else None
    same_plan = (not is_legacy(current) and current.plan_code == plan and current.cycle == cycle)
    if same_plan and not current.cancel_at_cycle_end:
        raise BillingError("This workspace is already on this plan.", 409, "ALREADY_ON_PLAN")
    upgrade = is_upgrade(plan, current, tenant)
    result["direction"] = "resubscribe" if same_plan else ("upgrade" if upgrade else "downgrade")
    patchable = (not is_legacy(current) and current.payment_method == "card"
                 and current.status == "active" and not current.cancel_at_cycle_end)
    next_charge = current.current_period_end if current.status in PAYING_STATUSES else current.start_at
    if patchable:
        result["mode"] = "update"
        if not upgrade and next_charge:
            result.update(starts="next_charge", starts_at=next_charge.isoformat())
    else:
        if next_charge and next_charge - now > MIN_START_AT_LEAD:
            result["billing_starts_at"] = next_charge.isoformat()
            if not upgrade or same_plan:
                result.update(starts="next_charge", starts_at=next_charge.isoformat())
    return result


def subscribe(tenant: Tenant, user: Any, plan: str, cycle: str = billing_config.DEFAULT_CYCLE,
              now: datetime | None = None) -> dict[str, Any]:
    now = now or _now()
    require_configured()
    if plan not in billing_config.PLAN_ORDER or cycle not in billing_config.OFFERED_CYCLES:
        raise BillingError("Choose a valid plan.")
    if tenant.billing_exempt:
        raise BillingError("This workspace does not need a subscription.", 409, "BILLING_EXEMPT")
    current = primary_row(tenant.id)
    if current is not None:
        return change(tenant, user, current, plan, cycle, now=now)

    start_at = None
    if _trial_active(tenant, now):
        ends = billing_access.trial_end(tenant)
        if ends and ends - now > MIN_START_AT_LEAD:
            start_at = ends
    row = _reusable_created_row(tenant, plan, cycle, None, now)
    if row is None:
        try:
            row = _create_row(tenant, plan, cycle, start_at=start_at, replaces=None)
        except razorpay_service.RazorpayError as exc:
            raise BillingError(str(exc), 502, "RAZORPAY_ERROR") from exc
    return _checkout_payload(row, tenant, user, mode="checkout")


def change(tenant: Tenant, user: Any, current: CrmSubscription, plan: str, cycle: str,
           now: datetime | None = None) -> dict[str, Any]:
    now = now or _now()
    info = preview(tenant, plan, cycle, now=now)
    upgrade = info["direction"] == "upgrade"
    if (not is_legacy(current) and current.status == "active" and not current.cancel_at_cycle_end
            and current.payment_method is None):
        try:
            refresh_from_razorpay(current)
        except razorpay_service.RazorpayError:
            pass  # unknown method -> safe new-subscription flow
        info = preview(tenant, plan, cycle, now=now)

    if info["mode"] == "update":
        when = "now" if upgrade else "cycle_end"
        plan_id = billing_config.plan_id(plan, cycle)
        try:
            razorpay_service.update_subscription(current.razorpay_subscription_id, plan_id, when)
        except razorpay_service.RazorpayError as exc:
            raise BillingError(str(exc), 502, "RAZORPAY_ERROR") from exc
        if upgrade:
            current.plan_code, current.cycle = plan, cycle
            current.razorpay_plan_id = plan_id
            current.amount_paise = billing_config.total_paise(plan, cycle)
            current.scheduled_plan_code = current.scheduled_change_at = None
        else:
            current.scheduled_plan_code = plan
            current.scheduled_change_at = current.current_period_end
        sync_tenant(tenant, now)
        return {"mode": "updated", "plan": plan, "direction": info["direction"],
                "effective": "now" if upgrade else "cycle_end",
                "effective_at": None if upgrade else (current.current_period_end.isoformat()
                                                       if current.current_period_end else None)}

    # UPI / e-mandate / legacy / turned-off autopay: a new subscription that
    # starts when the current paid period ends.
    next_charge = current.current_period_end if current.status in PAYING_STATUSES else current.start_at
    start_at = next_charge if next_charge and next_charge - now > MIN_START_AT_LEAD else None
    row = _reusable_created_row(tenant, plan, cycle, current, now)
    if row is None:
        try:
            row = _create_row(tenant, plan, cycle, start_at=start_at, replaces=current)
        except razorpay_service.RazorpayError as exc:
            raise BillingError(str(exc), 502, "RAZORPAY_ERROR") from exc
    payload = _checkout_payload(row, tenant, user, mode="checkout")
    payload["direction"] = info["direction"]
    return payload


# --------------------------------------------------------------------------- verify / cancel

def verify(tenant: Tenant, payment_id: str, subscription_id: str, signature: str,
           now: datetime | None = None) -> CrmSubscription:
    require_configured()
    if not razorpay_service.verify_subscription_payment(payment_id, subscription_id, signature):
        raise BillingError("Payment verification failed.", 400, "INVALID_SIGNATURE")
    row = CrmSubscription.query.filter_by(razorpay_subscription_id=subscription_id, tenant_id=tenant.id).first()
    if row is None:
        raise BillingError("Subscription not found for this workspace.", 404, "UNKNOWN_SUBSCRIPTION")
    if row.status == "created":
        row.status = "authenticated"
    try:
        refresh_from_razorpay(row)
    except razorpay_service.RazorpayError as exc:
        log.warning("Could not refresh subscription %s after checkout: %s", subscription_id, exc)
    _retire_replaced(row)
    sync_tenant(tenant, now)
    return row


def cancel(tenant: Tenant, now: datetime | None = None) -> dict[str, Any]:
    """Turn off autopay: cancel at the end of the paid cycle (admin request)."""
    require_configured()
    row = primary_row(tenant.id)
    if row is None:
        raise BillingError("There is no active autopay subscription.", 404, "NO_SUBSCRIPTION")
    if row.cancel_at_cycle_end:
        raise BillingError("Autopay is already turned off.", 409, "ALREADY_CANCELLED")
    immediately = row.status == "authenticated"  # mandate only, nothing charged yet
    try:
        razorpay_service.cancel_subscription(row.razorpay_subscription_id, cancel_at_cycle_end=not immediately)
    except razorpay_service.RazorpayError as exc:
        raise BillingError(str(exc), 502, "RAZORPAY_ERROR") from exc
    row.cancel_at_cycle_end = True
    for replacement in CrmSubscription.query.filter(
            CrmSubscription.replaces_subscription_id == row.razorpay_subscription_id,
            CrmSubscription.status.in_(("created", "authenticated"))).all():
        try:
            razorpay_service.cancel_subscription(replacement.razorpay_subscription_id, cancel_at_cycle_end=False)
            replacement.status = "cancelled"
        except razorpay_service.RazorpayError as exc:
            log.warning("Could not cancel pending replacement %s: %s", replacement.razorpay_subscription_id, exc)
    if immediately:
        row.status = "cancelled"
        if _trial_active(tenant, now or _now()):
            tenant.subscription_status = "trialing"
        else:
            sync_tenant(tenant, now)
    return {"ends_at": row.current_period_end.isoformat() if row.current_period_end and not immediately else None,
            "immediately": immediately}


# --------------------------------------------------------------------------- webhook

def _known_or_ours(sub_id: str | None, notes: dict[str, Any]) -> CrmSubscription | None | bool:
    row = CrmSubscription.query.filter_by(razorpay_subscription_id=sub_id).first() if sub_id else None
    if row is not None:
        return row
    app = str(notes.get("app") or notes.get("product") or "").lower()
    return app == "crm"


def _record_charge(row: CrmSubscription, payment: dict[str, Any], sub_entity: dict[str, Any]) -> None:
    payment_id = str(payment.get("id") or "").strip()
    if not payment_id or str(payment.get("status") or "captured") not in {"captured", "authorized"}:
        return
    amount = int(payment.get("amount") or 0)
    if is_legacy(row) and not row.amount_paise and amount:
        row.amount_paise = amount  # learn the legacy row's own price from Razorpay
    elif row.amount_paise and amount and amount != row.amount_paise:
        log.warning("Subscription %s charged %s paise, expected %s", row.razorpay_subscription_id, amount, row.amount_paise)
    if CrmBillingPayment.query.filter_by(razorpay_payment_id=payment_id).first():
        return
    db.session.add(CrmBillingPayment(
        tenant_id=row.tenant_id, razorpay_subscription_id=row.razorpay_subscription_id,
        razorpay_payment_id=payment_id, razorpay_invoice_id=payment.get("invoice_id"),
        amount_paise=amount, plan_code=row.plan_code,
        period_start=_ts(sub_entity.get("current_start")) or row.current_start,
        period_end=_ts(sub_entity.get("current_end")) or row.current_period_end,
        paid_at=_ts(payment.get("created_at")) or _now(),
    ))
    row.last_payment_error = None


def handle_event(event: dict[str, Any], now: datetime | None = None) -> str:
    """Apply one verified, de-duplicated Razorpay event. Returns a short status."""
    now = now or _now()
    name = str(event.get("event") or "")
    payload = event.get("payload") or {}
    sub_entity = (payload.get("subscription") or {}).get("entity") or {}
    payment = (payload.get("payment") or {}).get("entity") or {}
    invoice = (payload.get("invoice") or {}).get("entity") or {}

    if name == "invoice.paid" and invoice:
        found = _known_or_ours(invoice.get("subscription_id"), _notes(invoice))
        if not isinstance(found, CrmSubscription):
            return "ignored"
        record = (CrmBillingPayment.query.filter_by(razorpay_payment_id=invoice.get("payment_id")).first()
                  or CrmBillingPayment.query.filter_by(razorpay_invoice_id=invoice.get("id")).first())
        if record:
            record.razorpay_invoice_id = record.razorpay_invoice_id or invoice.get("id")
            record.invoice_url = invoice.get("short_url") or record.invoice_url
        return "processed"

    if name == "payment.failed" and payment and not sub_entity:
        sub_id = payment.get("subscription_id") or _notes(payment).get("subscription_id")
        found = _known_or_ours(sub_id, _notes(payment))
        if not isinstance(found, CrmSubscription):
            log.info("Ignoring payment.failed that is not a known CRM subscription")
            return "ignored"
        found.last_payment_error = str(payment.get("error_description") or "Payment failed")[:255]
        found.last_payment_failed_at = now
        return "processed"

    if not sub_entity:
        return "ignored"
    found = _known_or_ours(sub_entity.get("id"), _notes(sub_entity))
    if found is False:
        log.info("Ignoring %s for a subscription that is not a CRM workspace subscription", name)
        return "ignored"
    if found is True:
        # Ours by notes but missing locally (e.g. a crash before commit): adopt it.
        notes = _notes(sub_entity)
        tenant_id = str(notes.get("workspace_id") or notes.get("tenant_id") or "")
        tenant = db.session.get(Tenant, int(tenant_id)) if tenant_id.isdigit() else None
        mapped = billing_config.plan_for_razorpay_id(sub_entity.get("plan_id"))
        if tenant is None or mapped is None:
            log.warning("CRM subscription event %s could not be matched to a workspace", name)
            return "unknown_subscription"
        row = CrmSubscription(tenant_id=tenant.id, plan_code=mapped[0], cycle=mapped[1],
                              razorpay_plan_id=sub_entity.get("plan_id"),
                              razorpay_subscription_id=sub_entity["id"], status="created",
                              amount_paise=billing_config.total_paise(*mapped),
                              replaces_subscription_id=notes.get("replaces") or None, extra_user_count=0)
        db.session.add(row)
        db.session.flush()
    else:
        row = found

    apply_entity(row, sub_entity, now)
    if name == "subscription.charged" and payment:
        _record_charge(row, payment, sub_entity)
    if name == "payment.failed" and payment:
        row.last_payment_error = str(payment.get("error_description") or "Payment failed")[:255]
        row.last_payment_failed_at = now
    _retire_replaced(row)
    tenant = db.session.get(Tenant, row.tenant_id)
    if tenant is not None:
        sync_tenant(tenant, now)
    return "processed"


def receive_webhook(raw: bytes, signature: str, event_id_header: str | None) -> tuple[dict[str, Any], int]:
    """Verify, de-duplicate, store and apply a webhook. Returns (json, http status)."""
    if not billing_config.webhook_secret():
        log.error("Razorpay webhook received but no webhook secret is configured")
        return {"message": "Billing not configured"}, 503
    if not razorpay_service.verify_webhook(raw, signature):
        return {"message": "Invalid signature"}, 400
    try:
        event = json.loads(raw or b"{}")
    except ValueError:
        return {"message": "Invalid JSON"}, 400
    if not isinstance(event, dict):
        return {"message": "Invalid JSON"}, 400
    event_id = str(event_id_header or event.get("id") or "").strip()[:80]
    if not event_id:
        return {"status": "ignored"}, 200

    record = CrmPaymentEvent.query.filter_by(event_id=event_id).first()
    if record is not None and record.processed_at is not None:
        return {"status": "duplicate"}, 200
    if record is None:
        record = CrmPaymentEvent(event_id=event_id, event_type=str(event.get("event") or "")[:80],
                                 payload=raw.decode("utf-8", "replace"))
        db.session.add(record)
        try:
            db.session.flush()
        except IntegrityError:
            db.session.rollback()
            return {"status": "duplicate"}, 200

    payload = event.get("payload") or {}
    captured = (payload.get("payment") or {}).get("entity") or {}
    if event.get("event") == "payment.captured" and not payload.get("subscription"):
        record.processed_at = _now()
        record.payload = None  # payment-page purchases keep their own ledger
        if captured.get("invoice_id"):
            # A subscription charge: handled by subscription.charged.
            db.session.commit()
            return {"status": "ignored"}, 200
        # Old Razorpay Payment Page purchases keep their original handler.
        return {"status": "payment_page"}, 200
    try:
        status = handle_event(event)
        record.processed_at = _now()
        record.error = None
        if status == "ignored":
            record.payload = None  # never keep other apps' customer data
        db.session.commit()
    except Exception as exc:  # keep the event; Razorpay retries and we reprocess
        db.session.rollback()
        log.exception("Razorpay webhook %s failed", event_id)
        failed = CrmPaymentEvent.query.filter_by(event_id=event_id).first()
        if failed is None:
            failed = CrmPaymentEvent(event_id=event_id, event_type=str(event.get("event") or "")[:80],
                                     payload=raw.decode("utf-8", "replace"))
            db.session.add(failed)
        failed.error = type(exc).__name__[:255]
        db.session.commit()
        return {"status": "error"}, 500
    return {"status": status}, 200


# --------------------------------------------------------------------------- reconcile

def reconcile(limit: int = 200, now: datetime | None = None) -> dict[str, int]:
    """Re-fetch non-final subscriptions and fix drift from missed webhooks.

    Read-only towards Razorpay except for one case: a replacement that is
    already authorised whose old subscription has not been cancelled yet.
    """
    now = now or _now()
    counts = {"checked": 0, "changed": 0, "errors": 0, "invoices": 0}
    if not billing_config.configured():
        return counts
    abandoned_before = now - timedelta(days=2)
    rows = (CrmSubscription.query
            .filter(CrmSubscription.razorpay_subscription_id.isnot(None),
                    CrmSubscription.status.notin_(FINAL_STATUSES),
                    db.or_(CrmSubscription.status != "created", CrmSubscription.created_at >= abandoned_before))
            .order_by(CrmSubscription.id.asc()).limit(limit).all())
    tenants: set[int] = set()
    for row in rows:
        counts["checked"] += 1
        before = (row.status, row.current_period_end, row.plan_code, row.payment_method)
        try:
            refresh_from_razorpay(row)
            if is_legacy(row) and not row.amount_paise and row.razorpay_plan_id:
                item = (razorpay_service.fetch_plan(row.razorpay_plan_id).get("item") or {})
                if item.get("amount"):
                    row.amount_paise = int(item["amount"])
            _retire_replaced(row)
        except razorpay_service.RazorpayError:
            counts["errors"] += 1
            continue
        if before != (row.status, row.current_period_end, row.plan_code, row.payment_method):
            counts["changed"] += 1
        tenants.add(row.tenant_id)
    for tenant_id in tenants:
        tenant = db.session.get(Tenant, tenant_id)
        if tenant is not None:
            sync_tenant(tenant, now)
    for record in (CrmBillingPayment.query
                   .filter(CrmBillingPayment.invoice_url.is_(None), CrmBillingPayment.razorpay_invoice_id.isnot(None))
                   .limit(20).all()):
        try:
            record.invoice_url = razorpay_service.fetch_invoice(record.razorpay_invoice_id).get("short_url")
            counts["invoices"] += 1
        except razorpay_service.RazorpayError:
            counts["errors"] += 1
    db.session.commit()
    return counts


# --------------------------------------------------------------------------- status for the UI

def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def banner(tenant: Tenant, access: dict[str, Any], now: datetime | None = None) -> dict[str, Any] | None:
    """The single most important billing message for this workspace."""
    now = now or _now()
    phase, reason = access["phase"], access["reason"]
    if reason == "exempt":
        return None
    if phase == "locked":
        return {"kind": "locked", "tone": "red", "message": "Your workspace subscription is inactive. Subscribe to continue."}
    if phase == "read_only":
        lock_at = access.get("lock_at")
        suffix = f" Access will be locked on {lock_at:%d %b %Y}." if lock_at else ""
        return {"kind": "read_only", "tone": "red",
                "message": f"Your workspace is read-only. Set up autopay to continue.{suffix}"}
    if phase == "grace":
        return {"kind": "payment_failed", "tone": "red",
                "message": "Autopay payment failed, update your payment method.",
                "until": _iso(access.get("grace_ends_at"))}
    if reason == "trial" and tenant.subscription_status == "trialing":
        ends = access.get("access_ends_at")
        days = max(0, (ends - now).days + (1 if (ends - now).seconds else 0)) if ends else None
        return {"kind": "trial", "tone": "info", "days_left": days,
                "message": f"Trial ends in {days} day{'s' if days != 1 else ''}, set up autopay."}
    row = primary_row(tenant.id)
    if tenant.subscription_status == "active" and (row is None or row.cancel_at_cycle_end):
        ends = tenant.current_period_end
        if ends and ends - now <= billing_access.EXPIRY_WARNING:
            return {"kind": "expiring", "tone": "amber",
                    "message": f"Your plan ends on {ends:%d %b %Y}. Set up autopay to continue."}
    return None


def status(tenant: Tenant, now: datetime | None = None) -> dict[str, Any]:
    from services.plan_service import state

    now = now or _now()
    current_state = state(tenant, now)
    access = current_state["access"]
    row = primary_row(tenant.id)
    rows = tenant_rows(tenant.id)
    replacement = replacement_for(row) if row else None
    is_v2 = tenant.entitlement_version == CATALOGUE_VERSION
    effective_plan = current_state["plan_code"]

    subscription = None
    if row is not None:
        amount = row_amount_paise(row)
        next_charge = None
        if not row.cancel_at_cycle_end:
            next_charge = row.current_period_end if row.status in PAYING_STATUSES else row.start_at
        subscription = {
            "id": row.razorpay_subscription_id, "plan": row.plan_code, "plan_name": plan_name(row.plan_code),
            "cycle": row.cycle, "status": row.status, "payment_method": row.payment_method,
            "current_start": _iso(row.current_start), "current_end": _iso(row.current_period_end),
            "next_charge_at": _iso(next_charge), "amount_paise": amount,
            "amount_display": billing_config.rupees(amount) if amount else None,
            "cancel_at_cycle_end": bool(row.cancel_at_cycle_end), "is_legacy": is_legacy(row),
            "start_at": _iso(row.start_at),
        }

    scheduled = None
    if replacement is not None:
        upgrade = is_upgrade(replacement.plan_code, row, tenant)
        scheduled = {"plan": replacement.plan_code, "plan_name": plan_name(replacement.plan_code),
                     "effective": "now" if upgrade else "next_charge",
                     "billing_starts_at": _iso(replacement.start_at),
                     "amount_display": billing_config.rupees(row_amount_paise(replacement) or 0)}
    elif row is not None and row.scheduled_plan_code:
        scheduled = {"plan": row.scheduled_plan_code, "plan_name": plan_name(row.scheduled_plan_code),
                     "effective": "next_charge", "billing_starts_at": _iso(row.scheduled_change_at),
                     "amount_display": billing_config.rupees(billing_config.total_paise(row.scheduled_plan_code))}

    failure = None
    failing = next((r for r in reversed(rows) if r.last_payment_error or r.status in {"pending", "halted"}), None)
    if failing is not None and (failing.status in {"pending", "halted"} or (
            failing.last_payment_failed_at and now - failing.last_payment_failed_at < timedelta(days=7))):
        failure = {"since": _iso(failing.pending_since or failing.last_payment_failed_at),
                   "error": failing.last_payment_error, "status": failing.status,
                   "grace_ends_at": _iso(access.get("grace_ends_at")), "lock_at": _iso(access.get("lock_at"))}

    trial_ends = billing_access.trial_end(tenant) if tenant.subscription_status in {"trialing", "authenticated"} else None
    payments = (CrmBillingPayment.query.filter_by(tenant_id=tenant.id)
                .order_by(CrmBillingPayment.paid_at.desc()).limit(36).all())

    plans = []
    for code in billing_config.PLAN_ORDER:
        card = billing_config.price_card(code)
        if row is None:
            action = "subscribe"
        elif not is_legacy(row) and row.plan_code == code and not row.cancel_at_cycle_end:
            action = "current"
        elif replacement is not None and replacement.plan_code == code:
            action = "scheduled"
        else:
            action = "upgrade" if is_upgrade(code, row, tenant) else "downgrade"
            if not is_legacy(row) and row.plan_code == code:
                action = "resubscribe"
        plans.append({**card, "action": action,
                      "features": sorted(CATALOGUE[code]["features"]),
                      "limits": dict(CATALOGUE[code]["limits"])})

    return {
        "configured": billing_config.configured(),
        "message": None if billing_config.configured() else "Billing temporarily unavailable",
        "plan": effective_plan, "plan_name": plan_name(effective_plan),
        "catalogue_version": tenant.entitlement_version, "is_legacy_workspace": not is_v2,
        "status": tenant.subscription_status, "exempt": bool(tenant.billing_exempt),
        "access": {"phase": access["phase"], "reason": access["reason"],
                   "access_ends_at": _iso(access.get("access_ends_at")),
                   "grace_ends_at": _iso(access.get("grace_ends_at")), "lock_at": _iso(access.get("lock_at"))},
        "trial": {"active": access["reason"] == "trial", "ends_at": _iso(trial_ends)} if trial_ends else None,
        "subscription": subscription, "scheduled_change": scheduled, "payment_failure": failure,
        "banner": banner(tenant, access, now),
        "plans": plans,
        "payments": [{
            "id": p.razorpay_payment_id, "paid_at": _iso(p.paid_at), "plan": p.plan_code,
            "plan_name": plan_name(p.plan_code), "period_start": _iso(p.period_start),
            "period_end": _iso(p.period_end), "amount_paise": p.amount_paise,
            "amount_display": billing_config.rupees(p.amount_paise), "invoice_url": p.invoice_url,
        } for p in payments],
        "billing_details": {"gstin": tenant.billing_gstin, "legal_name": tenant.billing_legal_name,
                            "state": tenant.billing_state},
    }
