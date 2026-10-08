import json
import logging

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import billing_service
from auth import AuthenticatedUser, current_user
from billing_plans import PACKS, TRIAL_TOKENS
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


class BillingOut(BaseModel):
    balance_tokens: int
    trial_tokens: int
    razorpay_configured: bool
    razorpay_key_id: str | None
    packs: list[PackOut]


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
    return BillingOut(
        balance_tokens=billing_service.get_balance(db, user.tenant_id),
        trial_tokens=TRIAL_TOKENS,
        razorpay_configured=billing_service.is_configured(),
        razorpay_key_id=billing_service.razorpay_key_id(),
        packs=[PackOut(**p) for p in PACKS],
    )


@router.post("/orders", response_model=OrderOut)
def create_order(
    body: OrderRequest, user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)
) -> OrderOut:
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
async def razorpay_webhook(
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
