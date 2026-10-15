"""Plan & Billing: plans, current plan + usage, Razorpay checkout, cancel, webhook."""
import hashlib
import hmac
import json
import os
from datetime import datetime

import requests
from flask import Blueprint, g, jsonify, request

from db import get_db_connection
from services import plan_service

billing_bp = Blueprint("billing", __name__)
API = "https://api.razorpay.com/v1"
_GRANTS = {"active", "authenticated"}
_LAPSED = {"pending": "past_due", "halted": "halted", "cancelled": "cancelled", "completed": "cancelled", "expired": "expired"}


def _key(name):
    return (os.getenv(f"BILLING_{name}") or os.getenv(name) or "").strip()


def checkout_enabled() -> bool:
    """Online checkout is off while Razorpay runs on test keys (a test card would
    otherwise activate a real plan for free). BILLING_CHECKOUT_ENABLED overrides."""
    flag = os.getenv("BILLING_CHECKOUT_ENABLED", "").strip().lower()
    if flag:
        return flag in {"1", "true", "yes", "on"}
    return not _key("RAZORPAY_KEY_ID").startswith("rzp_test_")


CHECKOUT_CLOSED_MESSAGE = "Online payment is opening soon. Please contact DigiDARA to upgrade your plan."


def _configured():
    return bool(_key("RAZORPAY_KEY_ID") and _key("RAZORPAY_KEY_SECRET"))


def _razorpay(method, path, payload=None):
    response = requests.request(method, f"{API}{path}", json=payload, timeout=20,
                                auth=(_key("RAZORPAY_KEY_ID"), _key("RAZORPAY_KEY_SECRET")))
    data = response.json() if response.content else {}
    if response.status_code >= 400:
        raise RuntimeError((data.get("error") or {}).get("description") or f"Razorpay error {response.status_code}")
    return data


def _admin_only():
    if getattr(g, "user_role", None) not in ("COMPANY_ADMIN", "PLATFORM_SUPER_ADMIN"):
        return jsonify(success=False, error="Only an admin can change the plan."), 403
    return None


@billing_bp.get("/plans")
def plans():
    return jsonify(success=True, plans=plan_service.PLAN_CATALOG, gst_note="Prices exclude 18% GST.")


@billing_bp.get("/subscription")
def subscription():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        tenant = plan_service.load_tenant(cursor, g.tenant_id)
        current = plan_service.state(tenant)
        return jsonify(
            success=True, status=current["status"], plan_code=current["plan_code"], read_only=current["read_only"],
            period_end=current["period_end"].isoformat() if current["period_end"] else None,
            limits=current["limits"], usage={"employees": plan_service.employee_count(cursor, g.tenant_id)},
            online_payment=_configured() and checkout_enabled(),
        )
    finally:
        cursor.close()
        conn.close()


@billing_bp.post("/checkout")
def checkout():
    denied = _admin_only()
    if denied:
        return denied
    if not checkout_enabled():
        return jsonify(success=False, error=CHECKOUT_CLOSED_MESSAGE, message=CHECKOUT_CLOSED_MESSAGE), 503
    code = (request.get_json(silent=True) or {}).get("plan_code")
    if code not in plan_service.PLANS:
        return jsonify(success=False, error="Unknown plan"), 400
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT razorpay_plan_id FROM billing_plans WHERE code=%s", (code,))
        row = cursor.fetchone()
        if not row or not row["razorpay_plan_id"] or not _configured():
            return jsonify(success=False, error="This plan is not available for online payment yet."), 503
        tenant = plan_service.load_tenant(cursor, g.tenant_id)
        if tenant.get("subscription_status") in ("active", "past_due"):
            return jsonify(success=False, error="Cancel your current plan before choosing another."), 409
        try:
            sub = _razorpay("POST", "/subscriptions", {
                "plan_id": row["razorpay_plan_id"], "total_count": 120, "customer_notify": 1,
                "notes": {"product": "people", "tenant_id": str(g.tenant_id), "plan_code": code},
            })
        except (RuntimeError, requests.RequestException) as exc:
            return jsonify(success=False, error=str(exc) or "Could not reach Razorpay."), 502
        cursor.execute(
            "INSERT INTO billing_subscriptions (tenant_id, plan_code, razorpay_subscription_id, status) VALUES (%s,%s,%s,%s)",
            (g.tenant_id, code, sub["id"], sub.get("status", "created")),
        )
        conn.commit()
        return jsonify(success=True, razorpay_subscription_id=sub["id"], razorpay_key_id=_key("RAZORPAY_KEY_ID"), plan_code=code)
    finally:
        cursor.close()
        conn.close()


@billing_bp.post("/cancel")
def cancel():
    denied = _admin_only()
    if denied:
        return denied
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT razorpay_subscription_id FROM billing_subscriptions WHERE tenant_id=%s "
            "AND status IN ('active','authenticated','pending') ORDER BY id DESC LIMIT 1", (g.tenant_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify(success=False, error="No active plan to cancel."), 404
        try:
            _razorpay("POST", f"/subscriptions/{row['razorpay_subscription_id']}/cancel", {"cancel_at_cycle_end": 1})
        except (RuntimeError, requests.RequestException) as exc:
            return jsonify(success=False, error=str(exc)), 502
        return jsonify(success=True, message="Your plan will end at the close of the current billing period.")
    finally:
        cursor.close()
        conn.close()


@billing_bp.post("/webhook")
def webhook():
    raw = request.get_data()
    secret = _key("RAZORPAY_WEBHOOK_SECRET")
    signature = request.headers.get("X-Razorpay-Signature", "")
    if not secret or not hmac.compare_digest(hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest(), signature):
        return jsonify(success=False, error="Invalid signature"), 403
    event = json.loads(raw or b"{}")
    entity = ((event.get("payload") or {}).get("subscription") or {}).get("entity") or {}
    event_id = request.headers.get("X-Razorpay-Event-Id") or event.get("id") or ""
    if not event_id or (entity.get("notes") or {}).get("product") != "people":
        return jsonify(status="ignored")
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("INSERT IGNORE INTO billing_payment_events (event_id, event_type) VALUES (%s,%s)", (event_id, event.get("event", "")))
        if cursor.rowcount == 0:
            conn.commit()
            return jsonify(status="duplicate")
        cursor.execute("SELECT tenant_id, plan_code FROM billing_subscriptions WHERE razorpay_subscription_id=%s", (entity.get("id"),))
        sub = cursor.fetchone()
        if not sub:
            conn.commit()
            return jsonify(status="unknown_subscription")
        status = entity.get("status", "")
        period_end = datetime.utcfromtimestamp(entity["current_end"]) if entity.get("current_end") else None
        cursor.execute("UPDATE billing_subscriptions SET status=%s, current_period_end=%s WHERE razorpay_subscription_id=%s",
                       (status, period_end, entity["id"]))
        if status in _GRANTS:
            cursor.execute("UPDATE tenants SET plan_code=%s, subscription_status='active', current_period_end=%s WHERE id=%s",
                           (sub["plan_code"], period_end, sub["tenant_id"]))
        elif status in _LAPSED:
            cursor.execute(
                "UPDATE tenants SET subscription_status=%s WHERE id=%s AND plan_code=%s AND NOT EXISTS "
                "(SELECT 1 FROM billing_subscriptions s WHERE s.tenant_id=%s AND s.status='active' AND s.razorpay_subscription_id<>%s)",
                (_LAPSED[status], sub["tenant_id"], sub["plan_code"], sub["tenant_id"], entity["id"]))
        conn.commit()
        return jsonify(status="processed")
    finally:
        cursor.close()
        conn.close()
