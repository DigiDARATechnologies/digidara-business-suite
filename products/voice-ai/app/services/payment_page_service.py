"""Razorpay Payment Pages for plans and the dedicated-number add-on.

DigiDARA sells each plan (and the number add-on) through a fixed Razorpay
Payment Page. A payment is a one-off charge that buys one month:

* the billing page records an *intent* (workspace + email + product) and sends
  the admin to the page with their email prefilled;
* Razorpay's webhook (payment.captured / order.paid) reaches
  app/api/billing.py, which calls handle_webhook() here;
* the payment is matched to a product by its page id (or, failing that, its
  exact amount) and to a workspace by the payer's email (recent intent first,
  then the one workspace that has a user with that email);
* each Razorpay payment id is applied at most once (payment_page_payments is
  UNIQUE on it), because Razorpay sends several events for the same payment.

A payment that cannot be matched to exactly one workspace is stored as
'unmatched' and nothing is granted; an operator applies it with
scripts/payment_pages.py.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any, Optional
from urllib.parse import urlencode

logger = logging.getLogger("digidara.payment_pages")

PERIOD_DAYS = 30
INTENT_DAYS = 7
# A number slot this close to lapsing is renewed by the next number payment
# instead of a second slot being added.
RENEW_WINDOW_DAYS = 10

# Live Razorpay Payment Pages (amounts include 18% GST).
PAGES: dict[str, dict[str, Any]] = {
    "starter": {"page_id": "pl_TrF8vpSRtoL1Hl", "short_url": "https://rzp.io/rzp/TbPA8gZ", "amount_paise": 176882},
    "pro": {"page_id": "pl_TrFQ4lJzEU3jbm", "short_url": "https://rzp.io/rzp/uRgnBUh", "amount_paise": 589882},
    "premium": {"page_id": "pl_TrFYQtgZBmGupE", "short_url": "https://rzp.io/rzp/JCbvmH3O", "amount_paise": 1533882},
    "phone_number": {"page_id": "pl_TrFoxbUMVBKpFa", "short_url": "https://rzp.io/rzp/bH8384K", "amount_paise": 35282},
}
NUMBER_PRODUCT = "phone_number"


def _now() -> datetime:
    return datetime.utcnow()


def has_page(product: str) -> bool:
    return product in PAGES


def page_url(product: str, email: str = "") -> Optional[str]:
    page = PAGES.get(product)
    if not page:
        return None
    url = f"https://pages.razorpay.com/{page['page_id']}/view"
    return f"{url}?{urlencode({'email': email})}" if email else url


def record_intent(db: Any, tenant_id: int, user_id: int, email: str, product: str) -> None:
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO payment_page_intents (tenant_id, user_id, email, product) VALUES (%s,%s,%s,%s)",
        (tenant_id, user_id, (email or "").strip().lower(), product),
    )
    db.commit()


# ---------------------------------------------------------------- matching

def _product_for(payload: dict, payment: dict) -> Optional[str]:
    """The page id anywhere in the event wins; the exact amount is the fallback,
    used only for a plain captured payment that is not a subscription charge."""
    raw = json.dumps(payload)
    for product, page in PAGES.items():
        if page["page_id"] in raw:
            return product
    if payment.get("invoice_id") or payment.get("subscription_id"):
        return None
    amount = payment.get("amount")
    for product, page in PAGES.items():
        if amount == page["amount_paise"]:
            return product
    return None


def _payer_email(payment: dict) -> str:
    notes = payment.get("notes") if isinstance(payment.get("notes"), dict) else {}
    return str(payment.get("email") or notes.get("email") or "").strip().lower()


def _payer_phone(payment: dict) -> str:
    notes = payment.get("notes") if isinstance(payment.get("notes"), dict) else {}
    return str(payment.get("contact") or notes.get("phone") or "").strip()


def _tenant_for(db: Any, email: str, product: str) -> Optional[int]:
    if not email:
        return None
    cursor = db.cursor()
    cursor.execute(
        "SELECT tenant_id FROM payment_page_intents WHERE email=%s AND product=%s AND created_at>=%s "
        "ORDER BY id DESC LIMIT 1",
        (email, product, _now() - timedelta(days=INTENT_DAYS)),
    )
    intent = cursor.fetchone()
    if intent:
        return int(intent["tenant_id"])
    cursor.execute(
        "SELECT DISTINCT tenant_id FROM app_users WHERE LOWER(email)=%s AND is_active=1", (email,)
    )
    tenants = cursor.fetchall() or []
    return int(tenants[0]["tenant_id"]) if len(tenants) == 1 else None


# ---------------------------------------------------------------- granting

def _grant_plan(db: Any, tenant_id: int, plan_code: str) -> datetime:
    """One paid month of the plan: extends the period when renewing the same
    plan early, otherwise starts a fresh 30-day period now."""
    cursor = db.cursor()
    cursor.execute("SELECT plan_code, current_period_end FROM tenants WHERE id=%s", (tenant_id,))
    org = cursor.fetchone() or {}
    now = _now()
    end = org.get("current_period_end")
    renewing = org.get("plan_code") == plan_code and end is not None and end > now
    start = None if renewing else now
    new_end = (end if renewing else now) + timedelta(days=PERIOD_DAYS)
    cursor.execute(
        "UPDATE tenants o JOIN plans p ON p.code=%s "
        "SET o.subscription_status='active', o.plan_code=%s, o.monthly_call_limit=p.monthly_call_limit, "
        "    o.monthly_minute_limit=p.monthly_minute_limit, "
        "    o.current_period_start=COALESCE(%s, o.current_period_start), o.current_period_end=%s "
        "WHERE o.id=%s",
        (plan_code, plan_code, start, new_end, tenant_id),
    )
    return new_end


def _grant_number(db: Any, tenant_id: int) -> datetime:
    from app.services import number_slot_service

    cursor = db.cursor()
    cursor.execute(
        "SELECT id FROM number_slots WHERE tenant_id=%s AND source='manual' AND status='active' "
        "AND paid_until IS NOT NULL AND paid_until <= %s ORDER BY paid_until LIMIT 1",
        (tenant_id, _now() + timedelta(days=RENEW_WINDOW_DAYS)),
    )
    renew = cursor.fetchone()
    result = number_slot_service.grant_manual(db, tenant_id, months=1, slot_id=renew["id"] if renew else None)
    return result["paid_until"]


def apply_payment(db: Any, payment_row_id: int, tenant_id: int) -> datetime:
    """Grant the product of a stored payment to a workspace (webhook or operator)."""
    cursor = db.cursor()
    cursor.execute("SELECT product, status FROM payment_page_payments WHERE id=%s", (payment_row_id,))
    row = cursor.fetchone()
    if not row:
        raise ValueError(f"No payment {payment_row_id}")
    if row["status"] == "applied":
        raise ValueError(f"Payment {payment_row_id} is already applied")
    product = row["product"]
    paid_until = _grant_number(db, tenant_id) if product == NUMBER_PRODUCT else _grant_plan(db, tenant_id, product)
    cursor = db.cursor()
    cursor.execute(
        "UPDATE payment_page_payments SET status='applied', tenant_id=%s, paid_until=%s, applied_at=%s WHERE id=%s",
        (tenant_id, paid_until, _now(), payment_row_id),
    )
    cursor.execute(
        "INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,resource_id,result) "
        "VALUES (%s,NULL,'payment_page_applied','payment',%s,'success')",
        (tenant_id, str(payment_row_id)),
    )
    db.commit()
    return paid_until


def handle_webhook(db: Any, event_type: str, payload: dict) -> Optional[str]:
    """Apply a Payment Page payment. Returns 'applied', 'unmatched', 'duplicate',
    or None when the event is not a Payment Page payment."""
    if event_type not in ("payment.captured", "order.paid"):
        return None
    body = payload.get("payload") if isinstance(payload.get("payload"), dict) else {}
    payment = (body.get("payment") or {}).get("entity") or {}
    payment_id = payment.get("id")
    if not payment_id or payment.get("status") != "captured":
        return None
    product = _product_for(payload, payment)
    if not product:
        return None
    if payment.get("order_id"):
        cursor = db.cursor()
        cursor.execute("SELECT 1 FROM minute_topups WHERE razorpay_order_id=%s", (payment["order_id"],))
        if cursor.fetchone():
            return None  # an extra-minute pack, handled by the order flow

    cursor = db.cursor()
    cursor.execute("SELECT id FROM payment_page_payments WHERE razorpay_payment_id=%s", (payment_id,))
    if cursor.fetchone():
        return "duplicate"
    email = _payer_email(payment)
    tenant_id = _tenant_for(db, email, product)
    cursor.execute(
        "INSERT INTO payment_page_payments (razorpay_payment_id, product, amount_paise, email, phone, status, tenant_id) "
        "VALUES (%s,%s,%s,%s,%s,'unmatched',%s)",
        (payment_id, product, int(payment.get("amount") or 0), email, _payer_phone(payment), tenant_id),
    )
    row_id = int(cursor.lastrowid)
    db.commit()
    if tenant_id is None:
        logger.warning("Payment page payment %s (%s, %s) matched no single workspace", payment_id, product, email)
        return "unmatched"
    apply_payment(db, row_id, tenant_id)
    logger.info("Payment page payment %s applied: %s for tenant %s", payment_id, product, tenant_id)
    return "applied"


def plan_paid_by_page(db: Any, tenant_id: int) -> bool:
    """True when the workspace's current plan came from a Payment Page (no
    auto-renewing Razorpay subscription to cancel)."""
    cursor = db.cursor()
    cursor.execute(
        "SELECT 1 FROM payment_page_payments WHERE tenant_id=%s AND status='applied' AND product<>%s LIMIT 1",
        (tenant_id, NUMBER_PRODUCT),
    )
    return cursor.fetchone() is not None
