import json
import logging

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import billing_service
from auth import AuthenticatedUser, current_user
from billing_plans import EXTRA_CHANNEL_PAISE, PACKS, PLANS, TRIAL_DAYS, TRIAL_PLAN_TOKENS
import plan_service
import subscription_service
from models import Tenant
from database import get_db
from models import BillingTransaction

router = APIRouter(prefix="/api/billing", tags=["billing"])
logger = logging.getLogger("digidara.billing")


class PackOut(BaseModel):
    id: str
    label: str
    tokens: int
    amount_paise: int
    popular: bool = False


class PlanOut(BaseModel):
    code: str
    label: str
    amount_paise: int
    tokens: int
    social_channels: int
    documents: int | None
    channel_limit: int
    allowed_channels: list[str]
    popular: bool = False


class BillingOut(BaseModel):
    # Tokens left this month (plan tokens left + pack tokens); 0 when unlimited.
    balance_tokens: int
    unlimited: bool = False
    tokens_used: int = 0
    token_allowance: int | None = None
    pack_tokens: int = 0
    trial_tokens: int = TRIAL_PLAN_TOKENS
    trial_days: int = TRIAL_DAYS
    trial_ends_at: str | None = None
    channel_slots: int | None = None
    channels_used: int = 0
    allowed_channels: list[str] = []
    selected_channels: list[str] = []
    extra_channel_price_paise: int = EXTRA_CHANNEL_PAISE
    razorpay_configured: bool
    razorpay_key_id: str | None
    packs: list[PackOut]
    plans: list[PlanOut] = []
    plan: str = "free"
    subscription_status: str = "none"
    current_period_end: str | None = None


class SubscribeRequest(BaseModel):
    plan_code: str = Field(min_length=1, max_length=50)
    channels: list[str] | None = Field(default=None, max_length=4)


class SubscribeOut(BaseModel):
    subscription_id: str
    key_id: str
    plan_code: str


class OrderRequest(BaseModel):
    pack_id: str = Field(min_length=1, max_length=50)


class OrderOut(BaseModel):
    order_id: str
    amount_paise: int
    currency: str
    key_id: str
    pack_id: str


class VerifyRequest(BaseModel):
    razorpay_order_id: str = Field(min_length=1, max_length=64)
    razorpay_payment_id: str = Field(min_length=1, max_length=64)
    razorpay_signature: str = Field(min_length=1, max_length=256)


class VerifyOut(BaseModel):
    credited: bool
    balance_tokens: int


class TransactionOut(BaseModel):
    id: str
    pack_id: str
    tokens: int
    amount_paise: int
    currency: str
    status: str
    created_at: str
    paid_at: str | None


@router.get("", response_model=BillingOut)
def get_billing(user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)) -> BillingOut:
    tenant = db.get(Tenant, user.tenant_id)
    tokens = billing_service.token_status(db, user.tenant_id)
    return BillingOut(
        balance_tokens=tokens["left"] or 0,
        unlimited=tokens["unlimited"],
        tokens_used=tokens["used"],
        token_allowance=tokens["allowance"],
        pack_tokens=tokens["credits"],
        trial_ends_at=tenant.trial_ends_at.isoformat() if tenant and plan_service.trial_active(tenant) else None,
        channel_slots=plan_service.channel_policy(tenant)["limit"],
        channels_used=len(plan_service.selected_channels(db, tenant)),
        allowed_channels=plan_service.channel_policy(tenant)["allowed"],
        selected_channels=plan_service.selected_channels(db, tenant),
        razorpay_configured=billing_service.is_configured() and billing_service.checkout_enabled(),
        razorpay_key_id=billing_service.razorpay_key_id(),
        packs=[PackOut(**p) for p in PACKS],
        plans=[PlanOut(**p) for p in PLANS],
        plan=tenant.plan if tenant else "free",
        subscription_status=tenant.subscription_status if tenant else "none",
        current_period_end=tenant.current_period_end.isoformat() if tenant and tenant.current_period_end else None,
    )


@router.post("/subscribe", response_model=SubscribeOut)
def subscribe(
    body: SubscribeRequest, user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)
) -> SubscribeOut:
    if not billing_service.checkout_enabled():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=billing_service.CHECKOUT_CLOSED_MESSAGE)
    if user.role not in ("owner", "admin"):
        raise HTTPException(403, "Only workspace administrators can manage subscriptions.")
    tenant = db.get(Tenant, user.tenant_id)
    if tenant.subscription_status in ("active", "past_due", "paused"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cancel your current plan before choosing another.")
    try:
        sub_id = subscription_service.start_subscription(db, tenant, body.plan_code, body.channels)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except (subscription_service.PlanNotAvailable, billing_service.BillingNotConfigured) as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except httpx.HTTPError as exc:
        logger.error("Razorpay subscription creation failed: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not reach the payment provider.")
    from billing_whatsapp import record_cancellation
    record_cancellation(user.tenant_id,False)
    return SubscribeOut(subscription_id=sub_id, key_id=billing_service.razorpay_key_id() or "", plan_code=body.plan_code)


@router.post("/cancel")
def cancel(user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, str]:
    tenant = db.get(Tenant, user.tenant_id)
    if user.role not in ("owner", "admin"):
        raise HTTPException(403, "Only workspace administrators can manage subscriptions.")
    if not tenant.razorpay_subscription_id or tenant.subscription_status not in ("active", "created", "authenticated", "past_due", "paused"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active plan to cancel.")
    try:
        subscription_service.cancel_subscription(tenant)
    except httpx.HTTPError:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not reach the payment provider.")
    from billing_whatsapp import record_cancellation
    record_cancellation(user.tenant_id,True)
    if tenant.subscription_status != "active":
        tenant.subscription_status = "cancelled"
        db.commit()
        return {"message": "Auto-renewal cancelled."}
    return {"message": "Your plan will end at the close of the current billing period."}


@router.post("/orders", response_model=OrderOut)
def create_order(
    body: OrderRequest, user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)
) -> OrderOut:
    if not billing_service.checkout_enabled():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=billing_service.CHECKOUT_CLOSED_MESSAGE)
    try:
        tx = billing_service.create_order(db, user.tenant_id, body.pack_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown credit pack")
    except billing_service.BillingNotConfigured:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Payments are not set up yet.")
    except httpx.HTTPError as exc:
        logger.error("Razorpay order creation failed: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not reach the payment provider.")
    return OrderOut(
        order_id=tx.razorpay_order_id,
        amount_paise=tx.amount_paise,
        currency=tx.currency,
        key_id=billing_service.razorpay_key_id() or "",
        pack_id=tx.pack_id,
    )


@router.post("/verify", response_model=VerifyOut)
def verify_payment(
    body: VerifyRequest, user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)
) -> VerifyOut:
    """Checkout success callback. The signature proves Razorpay (not the
    browser) vouches for this payment; the order must belong to the caller's
    tenant. Safe to call repeatedly -- credit is applied once."""
    try:
        billing_service.verify_checkout_signature(
            body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature
        )
        credited = billing_service.mark_order_paid(
            db,
            order_id=body.razorpay_order_id,
            payment_id=body.razorpay_payment_id,
            tenant_id=user.tenant_id,
        )
    except billing_service.BillingNotConfigured:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Payments are not set up yet.")
    except billing_service.PaymentVerificationError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payment could not be verified.")
    return VerifyOut(credited=credited, balance_tokens=billing_service.get_balance(db, user.tenant_id))


@router.post("/webhook", include_in_schema=False)
async def razorpay_webhook(request: Request, x_razorpay_signature: str = Header(default=""), db: Session = Depends(get_db)) -> dict[str, str]:
    result = await _apply_razorpay_webhook(request, x_razorpay_signature, db)
    from billing_notifications import safe_enqueue
    safe_enqueue(json.loads(await request.body()))
    return result


async def _apply_razorpay_webhook(
    request: Request,
    x_razorpay_signature: str = Header(default=""),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Server-to-server backup for the checkout callback (covers a user who
    pays then closes the tab). Authenticated solely by the HMAC signature."""
    raw = await request.body()
    try:
        billing_service.verify_webhook_signature(raw, x_razorpay_signature)
    except billing_service.BillingNotConfigured:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Webhook not configured")
    except billing_service.PaymentVerificationError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid signature")

    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload")

    if str(event.get("event", "")).startswith("subscription."):
        logger.info("Subscription webhook %s: %s", event.get("event"), subscription_service.handle_event(db, event))
        return {"status": "ok"}
    if event.get("event") in ("payment.captured", "order.paid"):
        payload = event.get("payload") or {}
        payment = (payload.get("payment") or {}).get("entity") or {}
        order = (payload.get("order") or {}).get("entity") or {}
        order_id = payment.get("order_id") or order.get("id")
        payment_id = payment.get("id")
        if order_id and payment_id:
            try:
                billing_service.mark_order_paid(db, order_id=order_id, payment_id=payment_id)
            except billing_service.PaymentVerificationError:
                # Unknown order (e.g. created outside this app). Acknowledge so
                # Razorpay doesn't retry forever.
                logger.warning("Webhook for unknown Razorpay order %s", order_id)
    return {"status": "ok"}


@router.get("/transactions", response_model=list[TransactionOut])
def list_transactions(
    user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[TransactionOut]:
    rows = db.scalars(
        select(BillingTransaction)
        .where(BillingTransaction.tenant_id == user.tenant_id)
        .order_by(BillingTransaction.created_at.desc())
        .limit(50)
    )
    return [
        TransactionOut(
            id=t.id,
            pack_id=t.pack_id,
            tokens=t.tokens,
            amount_paise=t.amount_paise,
            currency=t.currency,
            status=t.status,
            created_at=t.created_at.isoformat(),
            paid_at=t.paid_at.isoformat() if t.paid_at else None,
        )
        for t in rows
    ]


class BillingWhatsAppIn(BaseModel):
    consent: bool = False

@router.get("/whatsapp-notifications")
def whatsapp_billing_settings(user: AuthenticatedUser = Depends(current_user)):
    if user.role not in ('owner','admin'): raise HTTPException(403, 'Workspace administrator required')
    from billing_whatsapp import preferences
    from billing_notifications import connect
    db=connect()
    try: return preferences(db,user.tenant_id)
    finally: db.close()

@router.put("/whatsapp-notifications")
def save_whatsapp_billing_settings(body: BillingWhatsAppIn, user: AuthenticatedUser = Depends(current_user)):
    if user.role not in ('owner','admin'): raise HTTPException(403, 'Workspace administrator required')
    from billing_whatsapp import save_consent
    from billing_notifications import connect
    db=connect()
    try: return save_consent(db,user.tenant_id,user.user_id,body.consent)
    except ValueError as exc: raise HTTPException(422,str(exc)) from exc
    finally: db.close()


class PlatformSelection(BaseModel):
    channels: list[str] = Field(max_length=4)


@router.put("/platforms")
def select_platforms(body: PlatformSelection, user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)):
    if user.role not in ("owner", "admin"):
        raise HTTPException(403, "Only workspace administrators can choose platforms.")
    tenant = db.scalar(select(Tenant).where(Tenant.id == user.tenant_id).with_for_update())
    if tenant is None:
        raise HTTPException(404, "Workspace not found.")
    policy = plan_service.channel_policy(tenant)
    choices = list(dict.fromkeys(body.channels))
    if any(c not in policy["allowed"] for c in choices) or (policy["limit"] is not None and len(choices) > policy["limit"]):
        raise HTTPException(422, "Choose platforms within your current plan allowance.")
    tenant.enabled_channels = choices
    db.commit()
    return {"channels": choices}
