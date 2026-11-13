"""Opt-in recurring billing. Provider authorisation never grants unpaid access."""
from datetime import datetime, timezone
from fastapi import HTTPException
from app.services import razorpay_service as provider

# Public live IDs verified read-only against Razorpay on 2026-11-11.
PLANS = {
    "starter": ("plan_Tyn3wWPDaYNz3Y", 149900, 176882),
    "pro": ("plan_Tyn6TOy956C31x", 499900, 589882),
    "growth_2026": ("plan_Tyn74Tlj0ebG3n", 799900, 943882),
    "premium": ("plan_Tyn7aOqwnbk9Rq", 1299900, 1533882),
    "phone_number": ("plan_Tyn8BCE4Rb5G5U", 29900, 35282),
}
LIVE = ("created", "authenticated", "active", "pending", "halted", "paused")


def available():
    import os
    if os.getenv("BILLING_AUTO_RENEWAL_ENABLED", "").strip().lower() not in {"1", "true", "yes", "on"}:
        return False
    flag = os.getenv("BILLING_CHECKOUT_ENABLED", "").strip().lower()
    if flag and flag not in {"1", "true", "yes", "on"}:
        return False
    return bool(provider.key_id().startswith("rzp_live_") and os.getenv("RAZORPAY_KEY_SECRET")
                and os.getenv("RAZORPAY_WEBHOOK_SECRET"))


def as_datetime(value):
    if not value: return None
    if isinstance(value, str): value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


def state(db, tenant_id):
    c = db.cursor()
    c.execute("SELECT plan_code,status,current_period_start,current_period_end,cancel_at_period_end "
              "FROM subscriptions WHERE tenant_id=%s AND status IN ('created','authenticated','active','pending','halted','paused') "
              "ORDER BY id DESC LIMIT 1", (tenant_id,))
    row = c.fetchone()
    return {"available": available(), "subscription": {
        "plan_code": row["plan_code"], "status": row["status"],
        "next_charge_at": str(row.get("current_period_end") or row.get("current_period_start") or "") or None,
        "cancel_at_period_end": bool(row.get("cancel_at_period_end")),
    } if row else None}


def begin(db, admin, product, slot_id=None):
    if not available(): raise HTTPException(503, "Live auto-renewal is not configured.")
    if product not in PLANS or (slot_id is not None and product != "phone_number"):
        raise HTTPException(422, "Choose a supported recurring plan.")
    tid = admin["tenant_id"]
    c = db.cursor()
    # Serialise checkouts for this workspace, including concurrent requests.
    c.execute("SELECT name,plan_code,subscription_status,current_period_end,razorpay_customer_id,billing_gstin,billing_legal_name FROM tenants WHERE id=%s FOR UPDATE", (tid,))
    org = c.fetchone()
    if not org: raise HTTPException(404, "Workspace not found.")
    start = None
    slot = None
    pending = None
    if product == "phone_number":
        if slot_id is not None:
            c.execute("SELECT id,source,status,paid_until,razorpay_subscription_id FROM number_slots WHERE id=%s AND tenant_id=%s FOR UPDATE", (slot_id,tid))
            slot = c.fetchone()
            if not slot or slot["source"] == "legacy" or slot["status"] != "active":
                raise HTTPException(409, "Select an active paid number slot.")
            if slot.get("razorpay_subscription_id"):
                raise HTTPException(409, "This number slot already has a recurring checkout. Cancel it before trying again.")
            start = as_datetime(slot.get("paid_until"))
        else:
            c.execute("SELECT id FROM number_slots WHERE tenant_id=%s AND status='pending' AND source='razorpay' LIMIT 1", (tid,))
            if c.fetchone(): raise HTTPException(409, "Finish or cancel your pending number checkout first.")
        from app.services.plan_service import phone_number_price_paise
        base = phone_number_price_paise()
    else:
        c.execute("SELECT price_inr_paise FROM plans WHERE code=%s AND is_active=TRUE", (product,))
        plan = c.fetchone()
        if not plan: raise HTTPException(422, "Plan is not available.")
        base = int(plan["price_inr_paise"])
        c.execute("SELECT id,plan_code,status,razorpay_subscription_id FROM subscriptions WHERE tenant_id=%s AND status IN ('created','authenticated','active','pending','halted','paused') ORDER BY id DESC LIMIT 1 FOR UPDATE", (tid,))
        pending = c.fetchone()
        if pending and pending.get("status") != "created":
            raise HTTPException(409, "An authorised subscription already exists. Contact support to change its plan.")
        paid_end = as_datetime(org.get("current_period_end"))
        if org.get("subscription_status") == "active" and paid_end and paid_end > datetime.utcnow():
            if org["plan_code"] != product:
                raise HTTPException(409, "Enable auto-renewal for your current paid plan; choose another plan after its paid period ends.")
            start = paid_end
        elif org.get("subscription_status") == "active" and not paid_end:
            raise HTTPException(409, "Contact DigiDARA to confirm the first billing date for this workspace.")
    plan_id, expected_base, expected_total = PLANS[product]
    if product == "growth_2026":
        c.execute("SELECT razorpay_plan_id FROM plans WHERE code=%s AND is_active=TRUE", (product,))
        plan_id = (c.fetchone() or {}).get("razorpay_plan_id")
    if not plan_id:
        raise HTTPException(503, "This recurring plan is not configured yet.")
    if int(base) != expected_base: raise HTTPException(409, "Recurring plan price needs review. No subscription was created.")
    remote = provider.fetch_plan(plan_id)
    item = remote.get("item") or {}
    if remote.get("period") != "monthly" or remote.get("interval") != 1 or item.get("currency") != "INR" or item.get("amount") != expected_total:
        raise HTTPException(409, "Razorpay plan does not match the displayed monthly price.")
    if pending:
        previous = provider.fetch_subscription(pending["razorpay_subscription_id"])
        if previous.get("status") not in ("created", "cancelled", "expired") or previous.get("paid_count") != 0:
            raise HTTPException(409, "This subscription has progressed beyond unpaid checkout. Refresh billing or contact support.")
        if previous["status"] == "created" and pending["plan_code"] == product:
            return {"razorpay_subscription_id": pending["razorpay_subscription_id"], "razorpay_key_id": provider.key_id(),
                    "first_charge_at": start.isoformat()+"Z" if start else None, "amount_paise": expected_total}
        if previous["status"] == "created":
            cancelled = provider.cancel_subscription(pending["razorpay_subscription_id"], cancel_at_cycle_end=False)
            if cancelled.get("status") != "cancelled" or cancelled.get("paid_count") != 0:
                raise HTTPException(409, "Could not confirm replacement of the unfinished checkout. Refresh billing before trying again.")
        c.execute("UPDATE subscriptions SET status='cancelled' WHERE id=%s AND tenant_id=%s AND status='created'", (pending["id"], tid))
    # UTC explicitly: Windows/local timezone must not shift a prepaid expiry.
    start_at = int(start.replace(tzinfo=timezone.utc).timestamp()) if start and start > datetime.utcnow() else None
    customer_id = org.get("razorpay_customer_id")
    gstin = org.get("billing_gstin")
    if not customer_id:
        customer_id = provider.create_customer(name=org.get("billing_legal_name") or org["name"],email=admin["email"],gstin=gstin)["id"]
        c.execute("UPDATE tenants SET razorpay_customer_id=%s WHERE id=%s", (customer_id,tid))
    elif gstin:
        # Before the subscription exists, so its first invoice carries the GSTIN.
        from app.services.gst_details_service import sync_customer
        sync_customer(customer_id, gstin, org.get("billing_legal_name"))
    notes = {"product":"voice-ai", "kind":"phone_number" if product == "phone_number" else "plan", "tenant_id":str(tid), "billing_mode":"auto_renewal"}
    if slot_id is not None: notes["slot_id"] = str(slot_id)
    sub = provider.create_subscription(plan_id,customer_id,notes=notes,start_at=start_at)
    if product == "phone_number":
        if slot:
            c.execute("UPDATE number_slots SET razorpay_subscription_id=%s,cancel_at_period_end=FALSE WHERE id=%s AND tenant_id=%s", (sub["id"],slot_id,tid))
        else:
            c.execute("INSERT INTO number_slots (tenant_id,source,status,razorpay_subscription_id) VALUES (%s,'razorpay','pending',%s)", (tid,sub["id"]))
    else:
        c.execute("INSERT INTO subscriptions (tenant_id,plan_code,razorpay_subscription_id,razorpay_customer_id,status,current_period_start) VALUES (%s,%s,%s,%s,%s,%s)",
                  (tid,product,sub["id"],customer_id,sub.get("status","created"),start if start_at else None))
    c.execute("INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,resource_id,result) VALUES (%s,%s,'auto_renewal_checkout','subscription',%s,'success')", (tid,admin["id"],sub["id"]))
    db.commit()
    return {"razorpay_subscription_id":sub["id"],"razorpay_key_id":provider.key_id(),"first_charge_at":start.isoformat()+"Z" if start_at else None,"amount_paise":expected_total}


def cancel(db, admin, slot_id=None):
    c = db.cursor(); tid=admin["tenant_id"]
    c.execute("SELECT id FROM tenants WHERE id=%s FOR UPDATE", (tid,)); c.fetchone()
    if slot_id is not None:
        c.execute("SELECT id,status,razorpay_subscription_id FROM number_slots WHERE id=%s AND tenant_id=%s AND status IN ('active','pending')", (slot_id,tid))
    else:
        c.execute("SELECT id,status,razorpay_subscription_id FROM subscriptions WHERE tenant_id=%s AND status IN ('created','authenticated','active','pending','halted','paused') ORDER BY id DESC LIMIT 1", (tid,))
    row=c.fetchone()
    if not row or not row.get("razorpay_subscription_id"): raise HTTPException(404,"No recurring checkout to cancel.")
    # Provider state is authoritative for an authorised number whose local slot
    # remains manual until its first paid recurring cycle.
    remote=provider.fetch_subscription(row["razorpay_subscription_id"])
    at_end=remote.get("status") == "active"
    provider.cancel_subscription(row["razorpay_subscription_id"],cancel_at_cycle_end=at_end)
    if slot_id is not None:
        if at_end:
            c.execute("UPDATE number_slots SET cancel_at_period_end=TRUE WHERE id=%s AND tenant_id=%s", (slot_id,tid))
        else:
            c.execute("UPDATE number_slots SET razorpay_subscription_id=NULL,cancel_at_period_end=FALSE WHERE id=%s AND tenant_id=%s AND source='manual'", (slot_id,tid))
            c.execute("UPDATE number_slots SET status='ended',ended_at=UTC_TIMESTAMP() WHERE id=%s AND tenant_id=%s AND status='pending'", (slot_id,tid))
    else:
        c.execute("UPDATE subscriptions SET cancel_at_period_end=TRUE,status=CASE WHEN %s THEN status ELSE 'cancelled' END WHERE id=%s AND tenant_id=%s", (at_end,row["id"],tid))
    c.execute("INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,resource_id,result) VALUES (%s,%s,'auto_renewal_cancel','subscription',%s,'success')", (tid,admin["id"],row["razorpay_subscription_id"]))
    db.commit()
    return {"message":"Auto-renewal cancelled. Existing paid access is preserved until its expiry."}



def resume(db, admin, slot_id=None):
    """Return the existing hosted authorisation link; never create a subscription."""
    from urllib.parse import urlsplit
    c = db.cursor()
    if slot_id is None:
        c.execute("SELECT razorpay_subscription_id FROM subscriptions WHERE tenant_id=%s AND status='created' ORDER BY id DESC LIMIT 1", (admin["tenant_id"],))
    else:
        c.execute("SELECT razorpay_subscription_id FROM number_slots WHERE id=%s AND tenant_id=%s AND razorpay_subscription_id IS NOT NULL", (slot_id,admin["tenant_id"]))
    row = c.fetchone()
    if not row:
        raise HTTPException(404,"No pending authorisation was found. Refresh billing.")
    remote = provider.fetch_subscription(row["razorpay_subscription_id"])
    if remote.get("status") != "created" or remote.get("paid_count",0):
        raise HTTPException(409,"This subscription is no longer awaiting authorisation. Refresh billing.")
    url = remote.get("short_url") or ""
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in {"rzp.io","rzp.pay","pages.razorpay.com"} or parsed.username or parsed.password or parsed.port not in (None,443):
        raise HTTPException(502,"Razorpay did not provide a valid secure authorisation link.")
    return {"url":url}
