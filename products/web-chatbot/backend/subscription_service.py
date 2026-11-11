"""Monthly plan subscriptions on Razorpay (alongside one-time token packs).

Every paid month ("subscription.charged") credits the plan's tokens exactly
once, recorded as a BillingTransaction keyed by the Razorpay payment id.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from billing_plans import get_plan
from billing_service import RAZORPAY_API, _keys
from models import BillingTransaction, RazorpayPlan, Tenant

_LAPSED = {"halted": "halted", "cancelled": "cancelled", "completed": "cancelled", "expired": "cancelled", "pending": "past_due", "paused": "paused"}


class PlanNotAvailable(Exception):
    pass


def recurring_amount_paise(plan: dict) -> int:
    """Monthly checkout total, including 18% GST; catalog prices stay pre-tax."""
    return (int(plan["amount_paise"]) * 118 + 50) // 100


def create_razorpay_plan(code: str) -> str:
    plan = get_plan(code)
    response = httpx.post(
        f"{RAZORPAY_API}/plans", auth=_keys(), timeout=15,
        json={"period": "monthly", "interval": 1,
              "item": {"name": f"DigiDARA Automation {plan['label']}", "amount": recurring_amount_paise(plan), "currency": "INR"},
              "notes": {"product": "automation", "plan_code": code}},
    )
    response.raise_for_status()
    return response.json()["id"]


def checkout_platforms(code: str, channels: list[str] | None) -> list[str]:
    plan = get_plan(code)
    if plan is None:
        raise ValueError("Unknown plan")
    if code in ("social", "premium"):
        return list(plan["allowed_channels"])
    if (not isinstance(channels, list) or len(channels) != plan["channel_limit"]
            or any(not isinstance(c, str) or c not in plan["allowed_channels"] for c in channels)
            or len(set(channels)) != len(channels)):
        raise ValueError(f"Choose exactly {plan['channel_limit']} platforms for {plan['label']}.")
    return sorted(channels)


def start_subscription(db: Session, tenant: Tenant, code: str, channels: list[str] | None = None) -> str:
    choices = checkout_platforms(code, channels)
    tenant = db.scalar(select(Tenant).where(Tenant.id == tenant.id).with_for_update().execution_options(populate_existing=True))
    if tenant.subscription_status in ("active", "past_due", "paused"):
        raise PlanNotAvailable("Cancel your current subscription before choosing another.")
    plan = get_plan(code)
    if plan is None:
        raise ValueError("Unknown plan")
    row = db.get(RazorpayPlan, code)
    if row is None or row.amount_paise not in (plan["amount_paise"], recurring_amount_paise(plan)):
        raise PlanNotAvailable("This plan is not available for online payment yet.")
    # Resume an unfinished mandate instead of creating duplicate renewals.
    if tenant.razorpay_subscription_id:
        existing = httpx.get(f"{RAZORPAY_API}/subscriptions/{tenant.razorpay_subscription_id}", auth=_keys(), timeout=15)
        existing.raise_for_status()
        sub = existing.json()
        if sub.get("status") not in ("cancelled", "completed", "expired"):
            if sub.get("plan_id") != row.razorpay_plan_id:
                raise PlanNotAvailable("Finish or cancel your existing subscription before choosing another plan.")
            try:
                old_choices = json.loads((sub.get("notes") or {}).get("platforms", "null"))
            except (ValueError, TypeError):
                old_choices = None
            if old_choices == choices:
                return sub["id"]
            if sub.get("status") != "created" or sub.get("paid_count") != 0:
                raise PlanNotAvailable("This subscription is already authorised. Complete its checkout or contact support to change platforms.")
            # Replace only a confirmed unpaid checkout when the selected platforms change.
            cancelled = httpx.post(f"{RAZORPAY_API}/subscriptions/{sub['id']}/cancel", auth=_keys(), timeout=15, json={"cancel_at_cycle_end": 0})
            cancelled.raise_for_status()
            result = cancelled.json()
            if result.get("status") != "cancelled" or result.get("paid_count") != 0:
                raise PlanNotAvailable("Could not confirm replacement of the unfinished checkout.")
    response = httpx.post(
        f"{RAZORPAY_API}/subscriptions", auth=_keys(), timeout=15,
        json={"plan_id": row.razorpay_plan_id, "total_count": 120, "customer_notify": 1,
              "notes": {"product": "automation", "tenant_id": tenant.id, "plan_code": code, "platforms": json.dumps(choices)}},
    )
    response.raise_for_status()
    sub_id = response.json()["id"]
    tenant.razorpay_subscription_id = sub_id
    tenant.subscription_status = "created"
    db.commit()
    return sub_id


def cancel_subscription(tenant: Tenant) -> None:
    response = httpx.post(
        f"{RAZORPAY_API}/subscriptions/{tenant.razorpay_subscription_id}/cancel",
        auth=_keys(), timeout=15, json={"cancel_at_cycle_end": 1 if tenant.subscription_status == "active" else 0},
    )
    response.raise_for_status()


def handle_event(db: Session, event: dict) -> str:
    """Apply a subscription.* webhook event. Returns a short status."""
    payload = event.get("payload") or {}
    sub = (payload.get("subscription") or {}).get("entity") or {}
    notes = sub.get("notes") or {}
    if notes.get("product") != "automation" or not notes.get("tenant_id"):
        return "ignored"
    tenant = db.get(Tenant, notes["tenant_id"])
    plan = get_plan(notes.get("plan_code", ""))
    if tenant is None or plan is None:
        return "unknown"
    # Only the subscription created for this workspace may change its access.
    if not sub.get("id") or tenant.razorpay_subscription_id != sub["id"]:
        return "unmatched"
    status = sub.get("status", "")
    period_end = datetime.fromtimestamp(sub["current_end"], tz=timezone.utc).replace(tzinfo=None) if sub.get("current_end") else None

    if event.get("event") == "subscription.charged":
        payment = (payload.get("payment") or {}).get("entity") or {}
        if not payment.get("id"):
            return "no_payment"
        row = db.get(RazorpayPlan, plan["code"])
        if (not row or sub.get("plan_id") != row.razorpay_plan_id
                or payment.get("status") != "captured" or payment.get("currency") != "INR"
                or payment.get("amount") != row.amount_paise or not period_end):
            return "invalid_payment"
        if tenant.current_period_end and period_end < tenant.current_period_end:
            return "stale"
        choices = None
        if "platforms" in notes or plan["code"] in ("social", "premium"):
            try:
                choices = checkout_platforms(plan["code"], json.loads(notes["platforms"]) if "platforms" in notes else None)
            except (ValueError, TypeError):
                return "invalid_platforms"

        snapshot = getattr(tenant, "pricing_snapshot", None)
        if snapshot and sub.get("current_start") and snapshot.get("paid_until"):
            if datetime.fromtimestamp(sub["current_start"], tz=timezone.utc).replace(tzinfo=None) >= datetime.fromisoformat(snapshot["paid_until"]):
                tenant.pricing_snapshot = None
        if choices is not None:
            tenant.enabled_channels = choices
        tenant.plan = plan["code"]
        tenant.subscription_status = "active"
        tenant.current_period_end = period_end
        tenant.razorpay_subscription_id = sub.get("id")
        db.add(BillingTransaction(
            tenant_id=tenant.id, pack_id=f"plan:{plan['code']}", tokens=plan["tokens"],
            amount_paise=payment["amount"], status="paid",
            razorpay_order_id=f"sub:{payment['id']}", razorpay_payment_id=payment["id"],
            paid_at=datetime.now(timezone.utc),
        ))
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            return "duplicate"  # this month was already credited
        # The plan's tokens are a monthly allowance (billing_service.token_allowance),
        # so nothing is added to the pack-token balance here.
        db.commit()
        return "credited"

    # Authorisation/activation is not proof of a paid billing cycle.
    if status in ("created", "authenticated") and tenant.subscription_status != "active":
        tenant.subscription_status = status
    elif status in _LAPSED:
        tenant.subscription_status = _LAPSED[status]
    db.commit()
    return "updated"
