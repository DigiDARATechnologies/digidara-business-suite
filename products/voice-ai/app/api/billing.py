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
import os
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.api.auth import current_admin
from app.database.db import get_db
from app.services import payment_page_service, razorpay_service

router = APIRouter(prefix="/billing", tags=["Billing"])


class PlanOut(BaseModel):
    code: str
    name: str
    price_inr_paise: int
    monthly_call_limit: int
    monthly_minute_limit: Optional[int] = None
    overage_paise_per_min: Optional[int] = None
    seat_limit: int
    campaign_limit: Optional[int] = None
    phone_number_limit: Optional[int] = None
    phone_number_price_paise: Optional[int] = None
    checkout_enabled: bool = True
    payment_page: bool = False


class UsageOut(BaseModel):
    plan_code: str
    minutes_used: int
    minute_limit: Optional[int] = None
    topup_minutes: int = 0
    period_start: str


class MinutePackOut(BaseModel):
    minutes: int
    price_paise: int
    rate_paise: int


class MinutePacksOut(BaseModel):
    packs: list[MinutePackOut]
    checkout_enabled: bool


class MinutePackCheckoutIn(BaseModel):
    minutes: int


class MinutePackCheckoutOut(BaseModel):
    razorpay_order_id: str
    razorpay_key_id: str
    amount_paise: int
    minutes: int


class SubscriptionOut(BaseModel):
    plan_code: str
    subscription_status: str
    current_period_end: Optional[str] = None
    cancel_at_period_end: bool = False
    paid_by_payment_page: bool = False


class CheckoutRequest(BaseModel):
    plan_code: str


class CheckoutOut(BaseModel):
    razorpay_subscription_id: str
    razorpay_key_id: str
    plan_code: str


def _audit(db, tenant_id: int, actor_user_id: int, action: str, resource_id: str) -> None:
    """Same shape as the tenant_renamed audit-log insert in auth.py."""
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,resource_id,result) "
        "VALUES (%s,%s,%s,'subscription',%s,'success')",
        (tenant_id, actor_user_id, action, resource_id),
    )


@router.get("/plans", response_model=list[PlanOut], summary="List active subscription plans")
def list_plans(admin: dict = Depends(current_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute(
        "SELECT code,name,price_inr_paise,monthly_call_limit,monthly_minute_limit,overage_paise_per_min,"
        "seat_limit,campaign_limit,phone_number_limit "
        "FROM plans WHERE is_active=TRUE ORDER BY sort_order, price_inr_paise ASC"
    )
    from app.services.plan_service import phone_number_price_paise
    number_price = phone_number_price_paise()
    online = checkout_enabled()
    return [
        {**row, "phone_number_price_paise": number_price, "checkout_enabled": online,
         "payment_page": payment_page_service.has_page(row["code"])}
        for row in cursor.fetchall()
    ]


class PaymentPageIn(BaseModel):
    product: str


class PaymentPageOut(BaseModel):
    url: str


@router.post("/payment-page", response_model=PaymentPageOut, summary="Razorpay Payment Page for a plan or the number add-on")
def open_payment_page(body: PaymentPageIn, admin: dict = Depends(current_admin), db=Depends(get_db)):
    """Remembers which workspace is paying (matched by email when the webhook
    arrives) and returns the page URL with the admin's email prefilled."""
    if not payment_page_service.has_page(body.product):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No payment page for that product.")
    if body.product == payment_page_service.NUMBER_PRODUCT:
        cursor = db.cursor()
        cursor.execute("SELECT id FROM number_slots WHERE tenant_id=%s AND source='manual' AND status='active' AND razorpay_subscription_id IS NOT NULL LIMIT 1", (admin["tenant_id"],))
        if cursor.fetchone():
            raise HTTPException(409,"A number renewal is already scheduled. Cancel it before paying once to renew.")
    if body.product != payment_page_service.NUMBER_PRODUCT:
        cursor = db.cursor()
        cursor.execute("SELECT id FROM subscriptions WHERE tenant_id=%s AND status IN ('created','authenticated','active','pending','halted','paused') LIMIT 1", (admin["tenant_id"],))
        if cursor.fetchone():
            raise HTTPException(409,"Cancel your recurring checkout before making a one-time plan payment.")
    payment_page_service.record_intent(db, admin["tenant_id"], admin["id"], admin["email"], body.product)
    return {"url": payment_page_service.page_url(body.product, admin["email"])}


@router.get("/usage", response_model=UsageOut, summary="Minutes used this month against the plan")
def get_usage(admin: dict = Depends(current_admin), db=Depends(get_db)):
    from datetime import datetime

    from app.services import entitlement_service, plan_service

    cursor = db.cursor()
    cursor.execute(
        "SELECT plan_code, monthly_minute_limit, current_period_start FROM tenants WHERE id=%s",
        (admin["tenant_id"],),
    )
    org = cursor.fetchone() or {}
    since = entitlement_service._current_period_start(org, datetime.utcnow())
    return {
        "plan_code": org.get("plan_code") or "",
        "minutes_used": plan_service.minutes_used(db, admin["tenant_id"], since),
        "minute_limit": org.get("monthly_minute_limit"),
        "topup_minutes": plan_service.topup_minutes(db, admin["tenant_id"], since),
        "period_start": since.isoformat(),
    }


class NumberSlotOut(BaseModel):
    id: int
    source: str
    status: str
    paid_until: Optional[str] = None
    cancel_at_period_end: bool = False
    auto_renewal_pending: bool = False


class NumberSlotsOut(BaseModel):
    price_paise: int
    live_slots: int
    numbers_used: int
    slots: list[NumberSlotOut]
    checkout_enabled: bool
    payment_page: bool = False


class NumberCheckoutOut(BaseModel):
    razorpay_subscription_id: str
    razorpay_key_id: str


@router.get("/numbers", response_model=NumberSlotsOut, summary="Paid dedicated-number slots")
def list_number_slots(admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services import number_slot_service as slots
    from app.services.plan_service import phone_number_price_paise

    rows = slots.list_slots(db, admin["tenant_id"])
    return {
        "price_paise": phone_number_price_paise(),
        "live_slots": slots.live_slot_count(db, admin["tenant_id"]),
        "numbers_used": len(slots.numbers_held(db, admin["tenant_id"])),
        "slots": [
            {"id": r["id"], "source": r["source"], "status": r["status"],
             "paid_until": r["paid_until"].isoformat() if r.get("paid_until") else None,
             "cancel_at_period_end": bool(r.get("cancel_at_period_end")),
             "auto_renewal_pending": bool(r.get("razorpay_subscription_id")) and (r["source"] == "manual" or r["status"] == "pending")}
            for r in rows
        ],
        "checkout_enabled": checkout_enabled(),
        "payment_page": payment_page_service.has_page(payment_page_service.NUMBER_PRODUCT),
    }


@router.post("/numbers/checkout", response_model=NumberCheckoutOut, summary="Buy a dedicated-number slot (monthly)")
def buy_number_slot(admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services import number_slot_service as slots

    if not checkout_enabled():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, CHECKOUT_CLOSED_MESSAGE)
    cursor = db.cursor()
    cursor.execute("SELECT razorpay_plan_id FROM addon_plans WHERE code='phone_number'")
    plan = cursor.fetchone()
    if not plan or not plan.get("razorpay_plan_id"):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Number add-on is not yet available for online payment.")
    cursor.execute("SELECT razorpay_customer_id, name FROM tenants WHERE id=%s", (admin["tenant_id"],))
    org = cursor.fetchone()
    customer_id = org.get("razorpay_customer_id")
    try:
        if not customer_id:
            customer_id = razorpay_service.create_customer(name=org["name"], email=admin["email"])["id"]
            cursor.execute("UPDATE tenants SET razorpay_customer_id=%s WHERE id=%s", (customer_id, admin["tenant_id"]))
        subscription = razorpay_service.create_subscription(
            plan["razorpay_plan_id"], customer_id,
            notes={"product": "voice-ai", "kind": "phone_number", "tenant_id": str(admin["tenant_id"])},
        )
    except razorpay_service.RazorpayNotConfiguredError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, CHECKOUT_CLOSED_MESSAGE) from exc
    slots.record_checkout(db, admin["tenant_id"], subscription["id"])
    _audit(db, admin["tenant_id"], admin["id"], "number_slot_checkout_started", subscription["id"])
    db.commit()
    return {"razorpay_subscription_id": subscription["id"], "razorpay_key_id": razorpay_service.key_id()}


@router.post("/numbers/{slot_id}/cancel", summary="Cancel a number slot at the end of its paid month")
def cancel_number_slot(slot_id: int, admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services import number_slot_service as slots

    cursor = db.cursor()
    cursor.execute(
        "SELECT id, source, razorpay_subscription_id FROM number_slots WHERE id=%s AND tenant_id=%s AND status='active'",
        (slot_id, admin["tenant_id"]),
    )
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Number slot not found.")
    if row["source"] != "razorpay":
        raise HTTPException(status.HTTP_409_CONFLICT, "This number was arranged with DigiDARA; contact DigiDARA to stop it.")
    try:
        razorpay_service.cancel_subscription(row["razorpay_subscription_id"], cancel_at_cycle_end=True)
    except razorpay_service.RazorpayNotConfiguredError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    slots.mark_cancel_requested(db, slot_id)
    _audit(db, admin["tenant_id"], admin["id"], "number_slot_cancel_requested", row["razorpay_subscription_id"])
    db.commit()
    return {"message": "The number stays active until the end of the paid month, then it is released."}


@router.get("/minute-packs", response_model=MinutePacksOut, summary="Extra-minute packs for this workspace")
def list_minute_packs(admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services import plan_service

    return {"packs": plan_service.minute_packs(db, admin["tenant_id"]), "checkout_enabled": checkout_enabled()}


@router.post("/minute-packs/checkout", response_model=MinutePackCheckoutOut, summary="Buy an extra-minute pack")
def buy_minute_pack(body: MinutePackCheckoutIn, admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services import plan_service

    if not checkout_enabled():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, CHECKOUT_CLOSED_MESSAGE)
    pack = next((p for p in plan_service.minute_packs(db, admin["tenant_id"]) if p["minutes"] == body.minutes), None)
    if pack is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "That minutes pack is not available for your plan.")
    try:
        order = razorpay_service.create_order(
            pack["price_paise"], f"minutes-{admin['tenant_id']}-{pack['minutes']}",
            {"product": "voice-ai", "kind": "minute_pack", "tenant_id": str(admin["tenant_id"]),
             "minutes": str(pack["minutes"])},
        )
    except razorpay_service.RazorpayNotConfiguredError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, CHECKOUT_CLOSED_MESSAGE) from exc
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO minute_topups (tenant_id,minutes,amount_paise,status,source,razorpay_order_id) "
        "VALUES (%s,%s,%s,'pending','razorpay',%s)",
        (admin["tenant_id"], pack["minutes"], pack["price_paise"], order["id"]),
    )
    db.commit()
    return {"razorpay_order_id": order["id"], "razorpay_key_id": razorpay_service.key_id(),
            "amount_paise": pack["price_paise"], "minutes": pack["minutes"]}


@router.get("/subscription", response_model=SubscriptionOut, summary="This tenant's current subscription state")
def get_subscription(admin: dict = Depends(current_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute(
        "SELECT plan_code,subscription_status,current_period_end FROM tenants WHERE id=%s",
        (admin["tenant_id"],),
    )
    org = cursor.fetchone()
    if not org:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
    cursor.execute(
        "SELECT cancel_at_period_end FROM subscriptions WHERE tenant_id=%s "
        "ORDER BY id DESC LIMIT 1",
        (admin["tenant_id"],),
    )
    latest = cursor.fetchone() or {}
    return SubscriptionOut(
        plan_code=org["plan_code"],
        subscription_status=org["subscription_status"],
        current_period_end=str(org["current_period_end"]) if org.get("current_period_end") else None,
        cancel_at_period_end=bool(latest.get("cancel_at_period_end")),
        paid_by_payment_page=payment_page_service.plan_paid_by_page(db, admin["tenant_id"]),
    )


def checkout_enabled() -> bool:
    """Online checkout is off while Razorpay runs on test keys (a test card would
    otherwise activate a real plan for free). BILLING_CHECKOUT_ENABLED overrides."""
    flag = os.getenv("BILLING_CHECKOUT_ENABLED", "").strip().lower()
    if flag:
        return flag in {"1", "true", "yes", "on"}
    return not (os.getenv("RAZORPAY_KEY_ID") or "").strip().startswith("rzp_test_")


CHECKOUT_CLOSED_MESSAGE = "Online payment is opening soon. Please contact DigiDARA to upgrade your plan."


@router.post("/checkout", response_model=CheckoutOut, summary="Start a Razorpay subscription checkout")
def create_checkout(
    body: CheckoutRequest, admin: dict = Depends(current_admin), db=Depends(get_db)
):
    if not checkout_enabled():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, CHECKOUT_CLOSED_MESSAGE)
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

    # One live subscription per workspace (QA 2026-10-06: the same plan could
    # be bought again and again, and two plans could be "subscribed" at once).
    cursor.execute(
        "SELECT s.razorpay_subscription_id, s.plan_code, s.status, p.name AS plan_name "
        "FROM subscriptions s LEFT JOIN plans p ON p.code=s.plan_code "
        "WHERE s.tenant_id=%s AND s.status IN (" + ",".join(["%s"] * len(_LIVE_STATUSES)) + ") "
        "ORDER BY s.id DESC LIMIT 1",
        (admin["tenant_id"], *_LIVE_STATUSES),
    )
    live = cursor.fetchone()
    if live:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"You're already subscribed to {live.get('plan_name') or live['plan_code']}. "
            "Cancel it before choosing another plan.",
        )
    # An unpaid checkout for the same plan is reused instead of creating another;
    # unpaid checkouts for other plans are cancelled so only one can complete.
    cursor.execute(
        "SELECT razorpay_subscription_id, plan_code FROM subscriptions "
        "WHERE tenant_id=%s AND status='created' ORDER BY id DESC",
        (admin["tenant_id"],),
    )
    for pending in cursor.fetchall() or []:
        if pending["plan_code"] == body.plan_code:
            return CheckoutOut(
                razorpay_subscription_id=pending["razorpay_subscription_id"],
                razorpay_key_id=razorpay_service.key_id(),
                plan_code=body.plan_code,
            )
        try:
            razorpay_service.cancel_subscription(pending["razorpay_subscription_id"], cancel_at_cycle_end=False)
        except Exception as exc:  # best effort: it was never paid
            print(f"[Billing] could not cancel unpaid checkout {pending['razorpay_subscription_id']}: {exc}")
        cursor.execute(
            "UPDATE subscriptions SET status='cancelled' WHERE razorpay_subscription_id=%s",
            (pending["razorpay_subscription_id"],),
        )

    cursor.execute(
        "SELECT razorpay_customer_id, name FROM tenants WHERE id=%s", (admin["tenant_id"],)
    )
    org = cursor.fetchone()
    customer_id = org.get("razorpay_customer_id")
    try:
        if not customer_id:
            customer = razorpay_service.create_customer(name=org["name"], email=admin["email"])
            customer_id = customer["id"]
            cursor.execute(
                "UPDATE tenants SET razorpay_customer_id=%s WHERE id=%s",
                (customer_id, admin["tenant_id"]),
            )
        subscription = razorpay_service.create_subscription(plan["razorpay_plan_id"], customer_id)
    except razorpay_service.RazorpayNotConfiguredError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    cursor.execute(
        "INSERT INTO subscriptions (tenant_id,plan_code,razorpay_subscription_id,razorpay_customer_id,status) "
        "VALUES (%s,%s,%s,%s,%s)",
        (admin["tenant_id"], body.plan_code, subscription["id"], customer_id, subscription.get("status", "created")),
    )
    _audit(db, admin["tenant_id"], admin["id"], "subscription_checkout_started", subscription["id"])
    db.commit()

    return CheckoutOut(
        razorpay_subscription_id=subscription["id"],
        razorpay_key_id=razorpay_service.key_id(),
        plan_code=body.plan_code,
    )


@router.post("/cancel", response_model=SubscriptionOut, summary="Cancel this tenant's subscription at period end")
def cancel_subscription(admin: dict = Depends(current_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute(
        "SELECT razorpay_subscription_id FROM subscriptions WHERE tenant_id=%s "
        "AND status IN ('active','created') ORDER BY id DESC LIMIT 1",
        (admin["tenant_id"],),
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
    _audit(db, admin["tenant_id"], admin["id"], "subscription_cancel_requested", sub["razorpay_subscription_id"])
    db.commit()
    return get_subscription(admin=admin, db=db)


# Razorpay subscription statuses -> what the workspace gets. "created" and
# "authenticated" mean checkout was opened / the card was entered but nothing
# has been charged: the workspace must not get the plan yet. QA 2026-10-06:
# the old map used event names ("activated", "charged") that never match a
# status, so every unknown status -- including "authenticated" -- fell back to
# "active" and the plan was granted before any payment.
_GRANTS_PLAN = {"active"}
_UNPAID = {"created", "authenticated"}
_ORG_STATUS = {
    "active": "active",
    "pending": "past_due",
    "halted": "past_due",
    "paused": "paused",
    "cancelled": "cancelled",
    "completed": "cancelled",
    "expired": "cancelled",
}
_LIVE_STATUSES = ("active", "authenticated", "pending", "halted")


@router.post("/webhook", summary="Razorpay webhook receiver (signature-verified, not admin-gated)")
async def razorpay_webhook(request: Request, db=Depends(get_db)):
    result = await _apply_razorpay_webhook(request, db)
    from app.services.billing_notifications import safe_enqueue
    safe_enqueue(json.loads(await request.body()))
    return result


async def _apply_razorpay_webhook(request: Request, db=Depends(get_db)):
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

    return process_verified_event(db, event_type, payload)


def process_verified_event(db, event_type: str, payload: dict[str, Any]):
    """Apply one signature-verified Razorpay event (also used to replay an
    already stored event, e.g. a payment that could not be matched)."""
    cursor = db.cursor()
    from app.services.subscription_button_service import prepare_webhook
    button_result = prepare_webhook(db, event_type, payload)
    if button_result:
        db.commit()
        return {"status": "processed", "subscription_button": button_result}

    # Plan / number bought on a Razorpay Payment Page: one paid month.
    page_result = payment_page_service.handle_webhook(db, event_type, payload)
    if page_result:
        db.commit()
        return {"status": "processed", "payment_page": page_result}

    # Extra-minute pack paid: credit it once (the row only moves pending -> paid).
    if event_type in ("order.paid", "payment.captured") and isinstance(payload.get("payload"), dict):
        payment = payload["payload"].get("payment", {}).get("entity", {}) or {}
        order = payload["payload"].get("order", {}).get("entity", {}) or {}
        order_id = order.get("id") or payment.get("order_id")
        if order_id:
            cursor.execute(
                "UPDATE minute_topups SET status='paid', paid_at=NOW() "
                "WHERE razorpay_order_id=%s AND status='pending'",
                (order_id,),
            )

    entity = (
        payload.get("payload", {}).get("subscription", {}).get("entity", {})
        if isinstance(payload.get("payload"), dict) else {}
    )
    razorpay_subscription_id = entity.get("id")
    razorpay_status = entity.get("status")
    # Number add-on subscriptions are tracked in number_slots, not plans.
    if razorpay_subscription_id and (entity.get("notes") or {}).get("kind") == "phone_number":
        from app.services import number_slot_service

        number_slot_service.apply_razorpay_event(db, entity)
        db.commit()
        return {"status": "processed"}
    if razorpay_subscription_id and razorpay_status:
        cursor.execute(
            "UPDATE subscriptions SET status=%s, "
            "current_period_start=COALESCE(FROM_UNIXTIME(%s), current_period_start), current_period_end=COALESCE(FROM_UNIXTIME(%s), current_period_end) "
            "WHERE razorpay_subscription_id=%s",
            (
                razorpay_status,
                entity.get("current_start"),
                entity.get("current_end"),
                razorpay_subscription_id,
            ),
        )
        cursor.execute(
            "SELECT tenant_id, plan_code FROM subscriptions WHERE razorpay_subscription_id=%s",
            (razorpay_subscription_id,),
        )
        sub = cursor.fetchone()
        recurring_paid = True
        if (entity.get("notes") or {}).get("billing_mode") == "auto_renewal":
            import time
            recurring_paid = bool(entity.get("paid_count", 0) > 0 and entity.get("current_start")
                                  and entity.get("current_end") and entity["current_start"] <= time.time()
                                  and entity["current_end"] > entity["current_start"])
        if sub and razorpay_status in _GRANTS_PLAN and recurring_paid:
            # Paid: the workspace gets this plan, its call limit and period.
            cursor.execute(
                "UPDATE tenants o "
                "JOIN plans p ON p.code=%s "
                "SET o.subscription_status='active', o.plan_code=%s, o.monthly_call_limit=p.monthly_call_limit, "
                "    o.monthly_minute_limit=p.monthly_minute_limit, "
                "    o.pricing_snapshot=CASE WHEN o.pricing_snapshot IS NOT NULL "
                "      AND FROM_UNIXTIME(%s)>=CAST(JSON_UNQUOTE(JSON_EXTRACT(o.pricing_snapshot,'$.paid_until')) AS DATETIME) "
                "      THEN NULL ELSE o.pricing_snapshot END, "
                "    o.current_period_start=FROM_UNIXTIME(%s), o.current_period_end=FROM_UNIXTIME(%s) "
                "WHERE o.id=%s",
                (
                    sub["plan_code"], sub["plan_code"], entity.get("current_start"),
                    entity.get("current_start"), entity.get("current_end"),
                    sub["tenant_id"],
                ),
            )
        elif sub and razorpay_status in _ORG_STATUS and razorpay_status not in _UNPAID and razorpay_status not in _GRANTS_PLAN:
            # Payment trouble or the end of a subscription only affects the
            # workspace if it is the plan the workspace is actually on.
            cursor.execute(
                "UPDATE tenants SET subscription_status=%s WHERE id=%s AND plan_code=%s "
                "AND (current_period_end IS NULL OR current_period_end<=UTC_TIMESTAMP()) "
                "AND NOT EXISTS (SELECT 1 FROM subscriptions s WHERE s.tenant_id=%s "
                "AND s.status='active' AND s.razorpay_subscription_id<>%s)",
                (
                    _ORG_STATUS[razorpay_status], sub["tenant_id"], sub["plan_code"],
                    sub["tenant_id"], razorpay_subscription_id,
                ),
            )

    db.commit()
    return {"status": "processed"}


class AutoRenewalIn(BaseModel):
    product: str
    slot_id: Optional[int] = None


class AutoRenewalCancelIn(BaseModel):
    slot_id: Optional[int] = None


@router.get("/auto-renewal", summary="Recurring plan status and next charge")
def auto_renewal_status(admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services.auto_renewal_service import state
    return state(db, admin["tenant_id"])


@router.post("/auto-renewal", summary="Opt in to monthly recurring checkout")
def start_auto_renewal(body: AutoRenewalIn, admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services.auto_renewal_service import begin
    try:
        return begin(db,admin,body.product,body.slot_id)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(502,"Could not start recurring checkout. Refresh billing before trying again.") from None


@router.post("/auto-renewal/cancel", summary="Stop recurring billing without removing paid access")
def stop_auto_renewal(body: AutoRenewalCancelIn, admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services.auto_renewal_service import cancel
    try:
        return cancel(db,admin,body.slot_id)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(502,"Could not confirm cancellation. Refresh billing and try again.") from None


@router.post("/auto-renewal/resume", summary="Continue an existing recurring authorisation")
def resume_auto_renewal(body: AutoRenewalCancelIn, admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services.auto_renewal_service import resume
    try:
        return resume(db,admin,body.slot_id)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502,"Could not reopen authorisation. Refresh billing and try again.") from None


class GstDetailsIn(BaseModel):
    gstin: Optional[str] = None
    legal_name: Optional[str] = None


@router.get("/gst-details", summary="Optional GSTIN shown on Razorpay invoices")
def gst_details(admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services import gst_details_service
    return gst_details_service.get(db, admin["tenant_id"])


@router.put("/gst-details", summary="Save or clear the optional GSTIN")
def save_gst_details(body: GstDetailsIn, admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services import gst_details_service
    return gst_details_service.save(db, admin["tenant_id"], body.gstin, body.legal_name)


@router.post("/subscription-button", summary="Workspace-bound Razorpay checkout")
def subscription_button_checkout(body: AutoRenewalIn, admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services.subscription_button_service import begin
    try:
        return begin(db, admin, body.product)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(502, "Could not open checkout. Please try again later.") from None


class BillingWhatsAppIn(BaseModel):
    consent: bool = False

@router.get("/whatsapp-notifications")
def whatsapp_billing_settings(admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services.billing_whatsapp import preferences
    return preferences(db, admin['tenant_id'])

@router.put("/whatsapp-notifications")
def save_whatsapp_billing_settings(body: BillingWhatsAppIn, admin: dict = Depends(current_admin), db=Depends(get_db)):
    from app.services.billing_whatsapp import save_consent
    try:
        return save_consent(db, admin['tenant_id'], admin['id'], body.consent)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
