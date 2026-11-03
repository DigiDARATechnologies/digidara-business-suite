"""Prepaid token credit: metering, enforcement and Razorpay top-ups.

Flow: every AI call goes through record_usage(), which logs a TokenUsage row
(per-agent analytics) and atomically decrements tenants.token_balance. Before
spending on the AI provider, channels call has_credit(); at <= 0 they stop
replying. Credit is added only by mark_order_paid(), which is idempotent --
the checkout callback and the Razorpay webhook may both fire for one payment.

Razorpay is called over plain httpx (no SDK dependency).
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import uuid
from datetime import datetime, timezone

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ai_client import ChatUsage
from billing_plans import TRIAL_PLAN_TOKENS, get_pack, get_plan
from email_client import send_email
from models import BillingTransaction, Tenant, TokenUsage, User

logger = logging.getLogger("digidara.billing")

RAZORPAY_API = "https://api.razorpay.com/v1"

# Shown to a website visitor when the business is out of credit.
OUT_OF_CREDIT_VISITOR_REPLY = (
    "Sorry, this assistant is temporarily unavailable. Please contact the business directly."
)
OUT_OF_CREDIT_OWNER_DETAIL = "You're out of token credits. Add credits in Billing to keep your agents replying."


class BillingNotConfigured(Exception):
    pass


class PaymentVerificationError(Exception):
    pass


# --------------------------------------------------------------------------
# Metering
# --------------------------------------------------------------------------

def get_balance(db: Session, tenant_id: str) -> int:
    return int(db.scalar(select(Tenant.token_balance).where(Tenant.id == tenant_id)) or 0)


def billing_enforced() -> bool:
    """BILLING_ENFORCED=0 (or false/off/no) lets every agent keep replying at a zero balance, for testing.
    Usage is still metered and balances still move; only the stop-at-zero rule is off."""
    return os.environ.get("BILLING_ENFORCED", "1").strip().lower() not in ("0", "false", "off", "no")


def month_start(now: datetime | None = None) -> datetime:
    now = now or datetime.utcnow()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def tokens_used(db: Session, tenant_id: str, since: datetime | None = None) -> int:
    """All AI tokens used this calendar month (replies and background work)."""
    return int(db.scalar(
        select(func.coalesce(func.sum(TokenUsage.input_tokens + TokenUsage.output_tokens), 0)).where(
            TokenUsage.tenant_id == tenant_id, TokenUsage.created_at >= (since or month_start()),
        )
    ) or 0)


def replies_used(db: Session, tenant_id: str, since: datetime | None = None) -> int:
    """Customer replies this month (for reporting only; billing is in tokens)."""
    return int(db.scalar(
        select(func.count()).select_from(TokenUsage).where(
            TokenUsage.tenant_id == tenant_id, TokenUsage.is_reply.is_(True),
            TokenUsage.created_at >= (since or month_start()),
        )
    ) or 0)


def token_allowance(tenant: Tenant | None) -> int | None:
    """This month's plan tokens (None = unlimited)."""
    if tenant is None:
        return 0
    if tenant.plan == "legacy":
        return None
    if tenant.subscription_status == "active":
        from plan_service import plan_for
        plan = plan_for(tenant)
        return plan["tokens"] if plan else 0
    if tenant.trial_ends_at and tenant.trial_ends_at > datetime.utcnow():
        return TRIAL_PLAN_TOKENS
    return 0


def token_status(db: Session, tenant_id: str) -> dict:
    """Plan tokens used/left this month plus carry-over pack tokens."""
    tenant = db.get(Tenant, tenant_id)
    allowance = token_allowance(tenant)
    used = tokens_used(db, tenant_id)
    credits = max(0, int(getattr(tenant, "token_balance", 0) or 0))
    if allowance is None:
        return {"unlimited": True, "allowance": None, "used": used, "credits": credits, "left": None}
    return {"unlimited": False, "allowance": allowance, "used": used, "credits": credits,
            "left": max(0, allowance - used) + credits}


def tokens_left(db: Session, tenant_id: str) -> int | None:
    return token_status(db, tenant_id)["left"]


def has_credit(db: Session, tenant_id: str) -> bool:
    if not billing_enforced():
        return True
    left = tokens_left(db, tenant_id)
    return left is None or left > 0


def record_usage(
    db: Session, *, tenant_id: str, agent_id: str, conversation_id: str, usage: ChatUsage, reply: bool = True,
) -> None:
    """Log one AI call. Its tokens come out of the month's plan tokens first,
    then out of pack tokens. Does NOT commit -- the caller's own commit makes
    the usage row and the charge land with the message it paid for.
    """
    total = int(usage.input_tokens) + int(usage.output_tokens)
    if total <= 0:
        return
    tenant = db.get(Tenant, tenant_id)
    allowance = token_allowance(tenant)
    used_before = tokens_used(db, tenant_id) if allowance is not None else 0
    db.add(
        TokenUsage(
            tenant_id=tenant_id,
            agent_id=agent_id,
            conversation_id=conversation_id,
            provider="openai",
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            is_reply=reply,
        )
    )
    if allowance is None:
        return
    credits = max(0, int(getattr(tenant, "token_balance", 0) or 0))
    plan_left = max(0, allowance - used_before)
    left_before = plan_left + credits
    from_packs = max(0, total - plan_left)
    if from_packs:
        # Atomic in SQL so concurrent chats can't lose each other's decrements.
        db.execute(update(Tenant).where(Tenant.id == tenant_id).values(token_balance=Tenant.token_balance - from_packs))
    if billing_enforced() and left_before > 0 and left_before - total <= 0:
        _notify_out_of_credit(db, tenant_id)


def _notify_out_of_credit(db: Session, tenant_id: str) -> None:
    """Best effort: never let an email problem break message delivery."""
    owner = db.scalar(select(User).where(User.tenant_id == tenant_id))
    if owner is None:
        return
    base = os.environ.get("PUBLIC_APP_BASE_URL", "http://localhost:3000").rstrip("/")
    try:
        send_email(
            to=owner.email,
            subject="Your DigiDARA agents have used all their AI tokens",
            body=(
                "Your AI tokens for this month have run out, so your AI agents have stopped replying.\n\n"
                f"Buy a token pack or upgrade your plan to resume instantly: {base}/dashboard\n"
                "(open Billing in the sidebar)."
            ),
        )
    except Exception:  # noqa: BLE001 -- includes EmailNotConfigured
        logger.warning("Out-of-credit email not sent for tenant %s", tenant_id, exc_info=True)


# --------------------------------------------------------------------------
# Razorpay
# --------------------------------------------------------------------------

def _keys() -> tuple[str, str]:
    key_id = os.environ.get("RAZORPAY_KEY_ID", "").strip()
    key_secret = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
    if not key_id or not key_secret:
        raise BillingNotConfigured("RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET must be configured.")
    return key_id, key_secret


def razorpay_key_id() -> str | None:
    return os.environ.get("RAZORPAY_KEY_ID", "").strip() or None


def is_configured() -> bool:
    try:
        _keys()
        return True
    except BillingNotConfigured:
        return False


def create_order(db: Session, tenant_id: str, pack_id: str) -> BillingTransaction:
    pack = get_pack(pack_id)
    if pack is None:
        raise ValueError("Unknown pack")
    key_id, key_secret = _keys()
    receipt = f"t{uuid.uuid4().hex[:30]}"  # Razorpay caps receipt at 40 chars
    response = httpx.post(
        f"{RAZORPAY_API}/orders",
        auth=(key_id, key_secret),
        json={
            "amount": pack["amount_paise"],
            "currency": "INR",
            "receipt": receipt,
            "notes": {"tenant_id": tenant_id, "pack_id": pack["id"]},
        },
        timeout=15,
    )
    response.raise_for_status()
    order_id = response.json()["id"]
    tx = BillingTransaction(
        tenant_id=tenant_id,
        pack_id=pack["id"],
        tokens=pack["tokens"],
        amount_paise=pack["amount_paise"],
        status="created",
        razorpay_order_id=order_id,
    )
    db.add(tx)
    db.commit()
    return tx


def _hmac_hex(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_checkout_signature(order_id: str, payment_id: str, signature: str) -> None:
    """Razorpay checkout: signature = HMAC_SHA256(order_id|payment_id, key_secret)."""
    _, key_secret = _keys()
    expected = _hmac_hex(key_secret, f"{order_id}|{payment_id}".encode("utf-8"))
    if not hmac.compare_digest(expected, signature or ""):
        raise PaymentVerificationError("Invalid payment signature")


def verify_webhook_signature(raw_body: bytes, signature: str) -> None:
    secret = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()
    if not secret:
        raise BillingNotConfigured("RAZORPAY_WEBHOOK_SECRET must be configured.")
    if not hmac.compare_digest(_hmac_hex(secret, raw_body), signature or ""):
        raise PaymentVerificationError("Invalid webhook signature")


def mark_order_paid(db: Session, *, order_id: str, payment_id: str, tenant_id: str | None = None) -> bool:
    """Credit the order's tokens exactly once. Returns True only for the call
    that actually performed the credit. `tenant_id`, when given (the
    authenticated checkout callback), must own the order.
    """
    tx = db.scalar(select(BillingTransaction).where(BillingTransaction.razorpay_order_id == order_id))
    if tx is None or (tenant_id is not None and tx.tenant_id != tenant_id):
        raise PaymentVerificationError("Order not found")
    # Compare-and-set: only one concurrent caller sees rowcount == 1.
    claimed = db.execute(
        update(BillingTransaction)
        .where(BillingTransaction.id == tx.id, BillingTransaction.status != "paid")
        .values(status="paid", razorpay_payment_id=payment_id, paid_at=datetime.now(timezone.utc))
    )
    if claimed.rowcount != 1:
        db.rollback()
        return False
    db.execute(update(Tenant).where(Tenant.id == tx.tenant_id).values(token_balance=Tenant.token_balance + tx.tokens))
    db.commit()
    return True


def checkout_enabled() -> bool:
    """Online checkout is off while Razorpay runs on test keys (a test card would
    otherwise activate a real plan for free). BILLING_CHECKOUT_ENABLED overrides."""
    flag = os.getenv("BILLING_CHECKOUT_ENABLED", "").strip().lower()
    if flag:
        return flag in {"1", "true", "yes", "on"}
    return not os.environ.get("RAZORPAY_KEY_ID", "").strip().startswith("rzp_test_")


CHECKOUT_CLOSED_MESSAGE = "Online payment is opening soon. Please contact DigiDARA to upgrade your plan."
