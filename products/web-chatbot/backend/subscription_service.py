"""Monthly plan subscriptions on Razorpay (alongside one-time token packs).

Every paid month ("subscription.charged") credits the plan's tokens exactly
once, recorded as a BillingTransaction keyed by the Razorpay payment id.
"""
from __future__ import annotations

from datetime import datetime, timezone

import httpx
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from billing_plans import get_plan
from billing_service import RAZORPAY_API, _keys
from models import BillingTransaction, RazorpayPlan, Tenant

_LAPSED = {"halted": "halted", "cancelled": "cancelled", "completed": "cancelled", "expired": "cancelled", "pending": "past_due"}


class PlanNotAvailable(Exception):
    pass


def create_razorpay_plan(code: str) -> str:
    plan = get_plan(code)
    response = httpx.post(
        f"{RAZORPAY_API}/plans", auth=_keys(), timeout=15,
        json={"period": "monthly", "interval": 1,
              "item": {"name": f"DigiDARA Automation {plan['label']}", "amount": plan["amount_paise"], "currency": "INR"},
              "notes": {"product": "automation", "plan_code": code}},
    )
    response.raise_for_status()
    return response.json()["id"]


def start_subscription(db: Session, tenant: Tenant, code: str) -> str:
    plan = get_plan(code)
    if plan is None:
        raise ValueError("Unknown plan")
    row = db.get(RazorpayPlan, code)
    if row is None or row.amount_paise != plan["amount_paise"]:
        raise PlanNotAvailable("This plan is not available for online payment yet.")
    response = httpx.post(
        f"{RAZORPAY_API}/subscriptions", auth=_keys(), timeout=15,
        json={"plan_id": row.razorpay_plan_id, "total_count": 120, "customer_notify": 1,
              "notes": {"product": "automation", "tenant_id": tenant.id, "plan_code": code}},
    )
    response.raise_for_status()
    sub_id = response.json()["id"]
    tenant.razorpay_subscription_id = sub_id
    db.commit()
    return sub_id


def cancel_subscription(tenant: Tenant) -> None:
    response = httpx.post(
        f"{RAZORPAY_API}/subscriptions/{tenant.razorpay_subscription_id}/cancel",
        auth=_keys(), timeout=15, json={"cancel_at_cycle_end": 1},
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
    status = sub.get("status", "")
    period_end = datetime.fromtimestamp(sub["current_end"], tz=timezone.utc).replace(tzinfo=None) if sub.get("current_end") else None

    if event.get("event") == "subscription.charged":
        payment = (payload.get("payment") or {}).get("entity") or {}
        if not payment.get("id"):
            return "no_payment"
        tenant.plan = plan["code"]
        tenant.subscription_status = "active"
        tenant.current_period_end = period_end
        tenant.razorpay_subscription_id = sub.get("id")
        db.add(BillingTransaction(
            tenant_id=tenant.id, pack_id=f"plan:{plan['code']}", tokens=plan["replies"],
            amount_paise=plan["amount_paise"], status="paid",
            razorpay_order_id=f"sub:{payment['id']}", razorpay_payment_id=payment["id"],
            paid_at=datetime.now(timezone.utc),
        ))
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            return "duplicate"  # this month was already credited
        # The plan's replies are a monthly allowance (billing_service.reply_allowance),
        # so nothing is added to the pack-reply balance here.
        db.commit()
        return "credited"

    if status in ("active", "authenticated"):
        tenant.plan = plan["code"]
        tenant.subscription_status = "active"
        tenant.current_period_end = period_end
    elif status in _LAPSED and tenant.razorpay_subscription_id == sub.get("id"):
        tenant.subscription_status = _LAPSED[status]
    db.commit()
    return "updated"
