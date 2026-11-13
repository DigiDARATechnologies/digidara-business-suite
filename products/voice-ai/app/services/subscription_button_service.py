"""Workspace-bound Razorpay Subscription Buttons; never resolve ownership by email."""
import hashlib
import secrets
from datetime import datetime, timedelta
from fastapi import HTTPException
from app.services import auto_renewal_service as renewal, payment_page_service as pages

# 13 Nov 2026: recreated with an optional GSTIN customer field (verified via
# the Razorpay API: each button holds exactly its own plan below).
BUTTONS = {
    "starter": "pl_TzfOwPHSYZr5ME",
    "pro": "pl_TzfRHDyM950JSQ",
    "growth_2026": "pl_TzfSbqIrbaSj3m",
    "premium": "pl_TzfThcOYEaNCb3",
    "phone_number": "pl_TzfUl2TD9F3n6F",
}


def gstin_from_notes(*entities) -> str | None:
    """The customer's optional GSTIN typed into the button's 'GSTIN' field.

    Razorpay returns custom field values in the payment/subscription notes;
    match the key case-insensitively. Invalid values are ignored -- a typo
    must never block activating a paid plan."""
    from app.services.gst_details_service import normalize_gstin
    for entity in entities:
        for key, value in ((entity or {}).get("notes") or {}).items():
            if "gstin" in str(key).lower() and isinstance(value, str) and value.strip():
                try:
                    return normalize_gstin(value)
                except HTTPException:
                    return None
    return None


def save_gstin_from_checkout(db, tenant_id, gstin, *entities) -> None:
    if not gstin:
        return
    c = db.cursor()
    c.execute("UPDATE tenants SET billing_gstin=%s WHERE id=%s", (gstin, tenant_id))
    c.execute("SELECT billing_legal_name, razorpay_customer_id FROM tenants WHERE id=%s", (tenant_id,))
    org = c.fetchone() or {}
    customer_id = next((e.get("customer_id") for e in entities if (e or {}).get("customer_id")), None) or org.get("razorpay_customer_id")
    from app.services.gst_details_service import sync_customer
    sync_customer(customer_id, gstin, org.get("billing_legal_name"))


def match_button_checkout(c, entity):
    """Find the workspace for a Subscription Button payment with no reference.

    13 Nov 2026: Razorpay's button form does not forward our hidden
    voice_checkout_reference field (notes held only email/phone/gstin), so
    Gia's Workspace paid for Starter + a number and neither was applied.
    Bind only when BOTH hold: that workspace opened checkout for exactly this
    plan within the last 2 hours (still unbound), and the payer's email is a
    user of that workspace. Ambiguity (several matches) binds nothing.
    """
    plan_id = entity.get("plan_id")
    product = next((p for p, v in renewal.PLANS.items() if v[0] and v[0] == plan_id), None)
    email = str(entity.get("customer_email") or (entity.get("notes") or {}).get("email") or "").strip().lower()
    created = entity.get("created_at")
    if not product or not email or not isinstance(created, (int, float)):
        return None
    # FROM_UNIXTIME keeps the comparison in MySQL's own session time zone
    # (the server stores TIMESTAMP columns as IST, not UTC).
    c.execute(
        "SELECT b.* FROM subscription_button_checkouts b "
        "WHERE b.product=%s AND b.binding IS NULL "
        "AND b.created_at BETWEEN FROM_UNIXTIME(%s) - INTERVAL 2 HOUR AND FROM_UNIXTIME(%s) + INTERVAL 5 MINUTE "
        "AND EXISTS (SELECT 1 FROM app_users u WHERE u.tenant_id=b.tenant_id AND LOWER(u.email)=%s) "
        "ORDER BY b.id DESC FOR UPDATE",
        (product, int(created), int(created), email),
    )
    rows = c.fetchall()
    if len({r["tenant_id"] for r in rows}) != 1:
        return None
    return rows[0]


def cancel_unpaid_checkout(subscription_id) -> bool:
    """True when the Razorpay subscription is (now) cancelled and never paid."""
    if not subscription_id:
        return True
    provider = renewal.provider
    remote = provider.fetch_subscription(subscription_id)
    if remote.get("paid_count") not in (0, None):
        return False
    if remote.get("status") == "cancelled":
        return True
    if remote.get("status") != "created":
        return False
    cancelled = provider.cancel_subscription(subscription_id, cancel_at_cycle_end=False)
    return cancelled.get("status") == "cancelled" and cancelled.get("paid_count") in (0, None)


def begin(db, admin, product):
    if not renewal.available():
        raise HTTPException(503, "Live checkout is unavailable.")
    if product not in BUTTONS:
        raise HTTPException(422, "Choose a supported product.")
    c = db.cursor()
    c.execute("SELECT subscription_status,current_period_end FROM tenants WHERE id=%s FOR UPDATE", (admin["tenant_id"],))
    org = c.fetchone()
    if not org:
        raise HTTPException(404, "Workspace not found.")
    if product != "phone_number":
        # 13 Nov 2026: a checkout opened and closed without paying stayed
        # 'created' and blocked every later Subscribe (4 workspaces stuck).
        # Cancel only those Razorpay confirms were never paid.
        c.execute("SELECT id,razorpay_subscription_id FROM subscriptions WHERE tenant_id=%s AND status='created'", (admin["tenant_id"],))
        for stale in c.fetchall():
            if not cancel_unpaid_checkout(stale.get("razorpay_subscription_id")):
                raise HTTPException(409, "Could not clear your unfinished checkout. Refresh billing and try again.")
            c.execute("UPDATE subscriptions SET status='cancelled' WHERE id=%s AND tenant_id=%s AND status='created'", (stale["id"], admin["tenant_id"]))
        c.execute("SELECT id FROM subscriptions WHERE tenant_id=%s AND status IN ('created','authenticated','active','pending','halted','paused') LIMIT 1", (admin["tenant_id"],))
        if c.fetchone():
            raise HTTPException(409, "Finish or cancel your existing recurring checkout first.")
        end = renewal.as_datetime(org.get("current_period_end"))
        if org.get("subscription_status") == "active" and (not end or end > datetime.utcnow()):
            raise HTTPException(409, "Your current plan is already paid. Contact support to schedule renewal without overlapping charges.")
    token = secrets.token_urlsafe(32)
    c.execute("INSERT INTO subscription_button_checkouts (token_hash,tenant_id,product,expires_at) VALUES (%s,%s,%s,%s)",
              (hashlib.sha256(token.encode()).hexdigest(), admin["tenant_id"], product, datetime.utcnow()+timedelta(minutes=15)))
    db.commit()
    return {"button_id": BUTTONS[product], "checkout_reference": token}


def prepare_webhook(db, event_type, payload):
    """Called only AFTER signature verification. Returns handled status, or None.

    Known button subscriptions are bound on first signed event and then use the
    existing paid-cycle handler. Missing references never fall back to email.
    """
    body = payload.get("payload") or {}
    entity = (body.get("subscription") or {}).get("entity") or {}
    payment = (body.get("payment") or {}).get("entity") or {}
    sub_id = entity.get("id")
    # Legacy app-created subscriptions have no button reference. Do not alter
    # their existing handler or require the new table for unrelated events.
    has_reference = any((e.get("notes") or {}).get("voice_checkout_reference") for e in (entity,payment,(body.get("order") or {}).get("entity") or {}))
    if not has_reference and (not sub_id or entity.get("plan_id") not in {v[0] for v in renewal.PLANS.values() if v[0]}):
        return None
    c = db.cursor()
    row = None
    if sub_id:
        c.execute("SELECT * FROM subscription_button_checkouts WHERE binding=%s FOR UPDATE", (sub_id,))
        row = c.fetchone()
    refs = {(e.get("notes") or {}).get("voice_checkout_reference") for e in (entity, payment, (body.get("order") or {}).get("entity") or {})}
    refs.discard(None)
    if len(refs) > 1:
        return "invalid_reference"
    if row is None and refs:
        token = next(iter(refs))
        if not isinstance(token, str) or len(token) > 100:
            return "invalid_reference"
        c.execute("SELECT * FROM subscription_button_checkouts WHERE token_hash=%s FOR UPDATE", (hashlib.sha256(token.encode()).hexdigest(),))
        row = c.fetchone()
        occurred = entity.get("created_at") or payment.get("created_at")
        when = datetime.utcfromtimestamp(occurred) if isinstance(occurred, (int,float)) else datetime.utcnow()
        if not row or (not row.get("binding") and row["expires_at"] < when):
            return "invalid_reference"
    if row is None and not refs and sub_id and entity.get("source") == "subscription_button":
        row = match_button_checkout(c, entity)
    if not row:
        return None
    product, tid = row["product"], row["tenant_id"]
    c.execute("SELECT id FROM tenants WHERE id=%s FOR UPDATE", (tid,))
    c.fetchone()
    save_gstin_from_checkout(db, tid, gstin_from_notes(payment, entity), payment, entity)
    if sub_id:
        if entity.get("plan_id") != renewal.PLANS[product][0]:
            return "invalid_plan"
        if row.get("binding") not in (None, sub_id):
            return "reference_already_used"
        if not row.get("binding"):
            if product == "phone_number":
                c.execute("INSERT INTO number_slots (tenant_id,source,status,razorpay_subscription_id) VALUES (%s,'razorpay','pending',%s)", (tid, sub_id))
            else:
                c.execute("SELECT id FROM subscriptions WHERE tenant_id=%s AND status IN ('created','authenticated','active','pending','halted','paused') LIMIT 1", (tid,))
                if c.fetchone():
                    return "existing_subscription"
                c.execute("INSERT INTO subscriptions (tenant_id,plan_code,razorpay_subscription_id,status) VALUES (%s,%s,%s,'created')", (tid, product, sub_id))
            c.execute("UPDATE subscription_button_checkouts SET binding=%s WHERE id=%s", (sub_id, row["id"]))
        entity["notes"] = {**(entity.get("notes") or {}), "billing_mode":"auto_renewal", "kind":"phone_number" if product == "phone_number" else "plan"}
        return None  # existing subscription handler checks paid_count/period
    # Recurring payment notifications may precede subscription.charged. They
    # must never be interpreted as one-time purchases.
    if payment.get("invoice_id") or payment.get("subscription_id"):
        return "awaiting_subscription_event"
    if event_type not in ("payment.captured", "order.paid") or payment.get("status") != "captured":
        return "awaiting_payment"
    pid = payment.get("id")
    if not pid or payment.get("currency") != "INR" or payment.get("amount") != renewal.PLANS[product][2]:
        return "invalid_payment"
    if row.get("binding"):
        return "duplicate" if row["binding"] == pid else "reference_already_used"
    c.execute("SELECT id FROM payment_page_payments WHERE razorpay_payment_id=%s", (pid,))
    if c.fetchone():
        return "duplicate"
    c.execute("INSERT INTO payment_page_payments (razorpay_payment_id,product,amount_paise,status,tenant_id) VALUES (%s,%s,%s,'unmatched',%s)", (pid,product,payment["amount"],tid))
    payment_row = c.lastrowid
    c.execute("UPDATE subscription_button_checkouts SET binding=%s WHERE id=%s", (pid,row["id"]))
    if product == "phone_number":
        end = datetime.utcnow()+timedelta(days=30)
        c.execute("INSERT INTO number_slots (tenant_id,source,status,paid_until) VALUES (%s,'manual','active',%s)", (tid,end))
    else:
        end = pages._grant_plan(db, tid, product)
    c.execute("UPDATE payment_page_payments SET status='applied',paid_until=%s,applied_at=UTC_TIMESTAMP() WHERE id=%s", (end,payment_row))
    c.execute("INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,resource_id,result) VALUES (%s,NULL,'subscription_button_paid','payment',%s,'success')", (tid,pid))
    return "applied"
