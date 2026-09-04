"""
Razorpay subscription billing.

Card capture happens entirely on Razorpay's own hosted Checkout widget --
this API only ever creates/reads subscription records and reacts to
webhook events; it never receives raw card data. Every route except the
webhook receiver requires an authenticated admin, matching every other
tenant-scoped router in this codebase.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.api.auth import current_admin
from app.database.db import get_db
from app.services import razorpay_service

router = APIRouter(prefix="/billing", tags=["Billing"])


class PlanOut(BaseModel):
    code: str
    name: str
    price_inr_paise: int
    monthly_call_limit: int
    seat_limit: int


class SubscriptionOut(BaseModel):
    plan_code: str
    subscription_status: str
    current_period_end: Optional[str] = None
    cancel_at_period_end: bool = False


class CheckoutRequest(BaseModel):
    plan_code: str


class CheckoutOut(BaseModel):
    razorpay_subscription_id: str
    razorpay_key_id: str
    plan_code: str


def _audit(db, organization_id: int, actor_user_id: int, action: str, resource_id: str) -> None:
    """Same shape as the organization_renamed audit-log insert in auth.py."""
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO audit_logs (organization_id,actor_user_id,action,resource_type,resource_id,result) "
        "VALUES (%s,%s,%s,'subscription',%s,'success')",
        (organization_id, actor_user_id, action, resource_id),
    )


@router.get("/plans", response_model=list[PlanOut], summary="List active subscription plans")
def list_plans(admin: dict = Depends(current_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute(
        "SELECT code,name,price_inr_paise,monthly_call_limit,seat_limit "
        "FROM plans WHERE is_active=TRUE ORDER BY price_inr_paise ASC"
    )
    return cursor.fetchall()


@router.get("/subscription", response_model=SubscriptionOut, summary="This organization's current subscription state")
def get_subscription(admin: dict = Depends(current_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute(
        "SELECT plan_code,subscription_status,current_period_end FROM organizations WHERE id=%s",
        (admin["organization_id"],),
    )
    org = cursor.fetchone()
    if not org:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization not found")
    cursor.execute(
        "SELECT cancel_at_period_end FROM subscriptions WHERE organization_id=%s "
        "ORDER BY id DESC LIMIT 1",
        (admin["organization_id"],),
    )
    latest = cursor.fetchone() or {}
    return SubscriptionOut(
        plan_code=org["plan_code"],
        subscription_status=org["subscription_status"],
        current_period_end=str(org["current_period_end"]) if org.get("current_period_end") else None,
        cancel_at_period_end=bool(latest.get("cancel_at_period_end")),
    )


@router.post("/checkout", response_model=CheckoutOut, summary="Start a Razorpay subscription checkout")
def create_checkout(
    body: CheckoutRequest, admin: dict = Depends(current_admin), db=Depends(get_db)
):
    cursor = db.cursor()
    cursor.execute(
        "SELECT razorpay_plan_id FROM plans WHERE code=%s AND is_active=TRUE", (body.plan_code,)
    )
    plan = cursor.fetchone()
    if not plan or not plan.get("razorpay_plan_id"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "This plan is not yet available for checkout (no Razorpay plan configured).",
        )

    cursor.execute(
        "SELECT razorpay_customer_id, name FROM organizations WHERE id=%s", (admin["organization_id"],)
    )
    org = cursor.fetchone()
    customer_id = org.get("razorpay_customer_id")
    try:
        if not customer_id:
            customer = razorpay_service.create_customer(name=org["name"], email=admin["email"])
            customer_id = customer["id"]
            cursor.execute(
                "UPDATE organizations SET razorpay_customer_id=%s WHERE id=%s",
                (customer_id, admin["organization_id"]),
            )
        subscription = razorpay_service.create_subscription(plan["razorpay_plan_id"], customer_id)
    except razorpay_service.RazorpayNotConfiguredError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    cursor.execute(
        "INSERT INTO subscriptions (organization_id,plan_code,razorpay_subscription_id,razorpay_customer_id,status) "
        "VALUES (%s,%s,%s,%s,%s)",
        (admin["organization_id"], body.plan_code, subscription["id"], customer_id, subscription.get("status", "created")),
    )
    _audit(db, admin["organization_id"], admin["id"], "subscription_checkout_started", subscription["id"])
    db.commit()

    return CheckoutOut(
        razorpay_subscription_id=subscription["id"],
        razorpay_key_id=razorpay_service.key_id(),
        plan_code=body.plan_code,
    )


@router.post("/cancel", response_model=SubscriptionOut, summary="Cancel this organization's subscription at period end")
def cancel_subscription(admin: dict = Depends(current_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute(
        "SELECT razorpay_subscription_id FROM subscriptions WHERE organization_id=%s "
        "AND status IN ('active','created') ORDER BY id DESC LIMIT 1",
        (admin["organization_id"],),
    )
    sub = cursor.fetchone()
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active subscription to cancel")

    try:
        razorpay_service.cancel_subscription(sub["razorpay_subscription_id"])
    except razorpay_service.RazorpayNotConfiguredError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    cursor.execute(
        "UPDATE subscriptions SET cancel_at_period_end=TRUE WHERE razorpay_subscription_id=%s",
        (sub["razorpay_subscription_id"],),
    )
    _audit(db, admin["organization_id"], admin["id"], "subscription_cancel_requested", sub["razorpay_subscription_id"])
    db.commit()
    return get_subscription(admin=admin, db=db)


_TERMINAL_TO_ORG_STATUS = {
    "activated": "active",
    "charged": "active",
    "completed": "cancelled",
    "cancelled": "cancelled",
    "halted": "past_due",
    "pending": "past_due",
}


@router.post("/webhook", summary="Razorpay webhook receiver (signature-verified, not admin-gated)")
async def razorpay_webhook(request: Request, db=Depends(get_db)):
    raw_body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")
    if not razorpay_service.verify_webhook_signature(raw_body, signature):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid Razorpay webhook signature")

    payload: dict[str, Any] = json.loads(raw_body or b"{}")
    event_id = request.headers.get("X-Razorpay-Event-Id") or payload.get("id") or ""
    event_type = payload.get("event", "")

    cursor = db.cursor()
    if event_id:
        cursor.execute(
            "SELECT 1 FROM payment_webhook_events WHERE razorpay_event_id=%s", (event_id,)
        )
        if cursor.fetchone():
            return {"status": "duplicate_ignored"}
        cursor.execute(
            "INSERT INTO payment_webhook_events (razorpay_event_id,event_type,payload_json,processed_at) "
            "VALUES (%s,%s,%s,NOW())",
            (event_id, event_type, json.dumps(payload)),
        )

    entity = (
        payload.get("payload", {}).get("subscription", {}).get("entity", {})
        if isinstance(payload.get("payload"), dict) else {}
    )
    razorpay_subscription_id = entity.get("id")
    razorpay_status = entity.get("status")
    if razorpay_subscription_id and razorpay_status:
        cursor.execute(
            "UPDATE subscriptions SET status=%s, "
            "current_period_start=FROM_UNIXTIME(%s), current_period_end=FROM_UNIXTIME(%s) "
            "WHERE razorpay_subscription_id=%s",
            (
                razorpay_status,
                entity.get("current_start"),
                entity.get("current_end"),
                razorpay_subscription_id,
            ),
        )
        cursor.execute(
            "SELECT organization_id, plan_code FROM subscriptions WHERE razorpay_subscription_id=%s",
            (razorpay_subscription_id,),
        )
        sub = cursor.fetchone()
        if sub:
            org_status = _TERMINAL_TO_ORG_STATUS.get(razorpay_status, sub.get("status") or "active")
            cursor.execute(
                "UPDATE organizations o "
                "JOIN plans p ON p.code=%s "
                "SET o.subscription_status=%s, o.plan_code=%s, o.monthly_call_limit=p.monthly_call_limit, "
                "    o.current_period_start=FROM_UNIXTIME(%s), o.current_period_end=FROM_UNIXTIME(%s) "
                "WHERE o.id=%s",
                (
                    sub["plan_code"], org_status, sub["plan_code"],
                    entity.get("current_start"), entity.get("current_end"),
                    sub["organization_id"],
                ),
            )

    db.commit()
    return {"status": "processed"}
