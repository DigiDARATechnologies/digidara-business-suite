"""Minimal Razorpay Subscriptions client over its REST API (no SDK dependency).

Keys come from BILLING_RAZORPAY_KEY_ID / BILLING_RAZORPAY_KEY_SECRET (falling back
to RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET; test keys = test mode);
webhooks are verified with RAZORPAY_WEBHOOK_SECRET.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from urllib.parse import urlencode
from typing import Any

import requests

API = "https://api.razorpay.com/v1"

# Low-value amounts used only in the explicitly enabled checkout-validation
# environments. Distinct amounts make the selected plan independently
# verifiable when Razorpay reports a captured payment.
VALIDATION_PLAN_AMOUNTS_PAISE = {
    "starter": 100,
    "pro": 200,
    "premium": 300,
}


class RazorpayError(Exception):
    pass


def _env(name: str) -> str:
    return (os.getenv(f"BILLING_{name}") or os.getenv(name) or "").strip()


def key_id() -> str:
    return _env("RAZORPAY_KEY_ID")


def test_mode() -> bool:
    return key_id().startswith("rzp_test_")


def live_validation_mode() -> bool:
    """Explicit opt-in for a real low-value production validation payment."""
    flag = os.getenv("BILLING_LIVE_VALIDATION_ENABLED", "").strip().lower()
    return key_id().startswith("rzp_live_") and flag in {"1", "true", "yes", "on"}


def checkout_amount_paise(catalog_amount_paise: int, plan_code: str | None = None) -> int:
    """Return the amount sent to Razorpay.

    A fixed low amount is supported only with Razorpay test keys. This keeps
    the catalogue and production prices unchanged while allowing every plan
    and seat combination to be exercised end-to-end.
    """
    if (test_mode() or live_validation_mode()) and plan_code in VALIDATION_PLAN_AMOUNTS_PAISE:
        return VALIDATION_PLAN_AMOUNTS_PAISE[plan_code]

    raw = ""
    if test_mode():
        raw = os.getenv("BILLING_TEST_AMOUNT_PAISE", "").strip()
    elif live_validation_mode():
        raw = os.getenv("BILLING_LIVE_VALIDATION_AMOUNT_PAISE", "").strip()
    if not raw:
        return ((int(catalog_amount_paise) * 118 + 50) // 100
                if os.getenv("BILLING_GST_INCLUSIVE", "").strip().lower() in {"1", "true", "yes", "on"}
                else catalog_amount_paise)
    try:
        return max(100, int(raw))
    except ValueError:
        return catalog_amount_paise


def checkout_enabled() -> bool:
    """Online checkout is off while Razorpay runs on test keys (a test card would
    otherwise activate a real plan for free). BILLING_CHECKOUT_ENABLED overrides."""
    flag = os.getenv("BILLING_CHECKOUT_ENABLED", "").strip().lower()
    if flag:
        return flag in {"1", "true", "yes", "on"}
    return not key_id().startswith("rzp_test_")


CHECKOUT_CLOSED_MESSAGE = "Online payment is opening soon. Please contact DigiDARA to upgrade your plan."


def configured() -> bool:
    return bool(key_id() and _env("RAZORPAY_KEY_SECRET"))


def checkout_ready() -> bool:
    return configured() and checkout_enabled()


def checkout_unavailable_reason() -> str | None:
    if not configured():
        return "Online payment is not configured on this server."
    if not checkout_enabled():
        return "Online payment is disabled for the configured Razorpay environment."
    return None


def test_upgrade_enabled() -> bool:
    flag = os.getenv("BILLING_TEST_UPGRADE_ENABLED", "").strip().lower()
    return flag in {"1", "true", "yes", "on"} and not configured()


def _call(method: str, path: str, payload: dict | None = None) -> dict[str, Any]:
    if not configured():
        raise RazorpayError("Online payment is not configured on this server.")
    try:
        response = requests.request(
            method, f"{API}{path}", json=payload, timeout=20,
            auth=(key_id(), _env("RAZORPAY_KEY_SECRET")),
        )
    except requests.RequestException as exc:
        raise RazorpayError("Could not reach Razorpay. Try again in a moment.") from exc
    data = response.json() if response.content else {}
    if response.status_code >= 400:
        detail = (data.get("error") or {}).get("description") if isinstance(data, dict) else None
        raise RazorpayError(detail or f"Razorpay error {response.status_code}")
    return data


def create_plan(code: str, name: str, amount_paise: int) -> dict[str, Any]:
    return _call("POST", "/plans", {
        "period": "monthly", "interval": 1,
        "item": {"name": f"DigiDARA AI Powered CRM {name}", "amount": checkout_amount_paise(amount_paise, code.split("-plus-", 1)[0]), "currency": "INR"},
        "notes": {"product": "crm", "plan_code": code},
    })


def create_payment_link(*, amount_paise: int, reference_id: str, description: str,
                        customer_name: str, customer_email: str, customer_contact: str | None,
                        callback_url: str, notes: dict[str, str]) -> dict[str, Any]:
    """Create a one-time hosted checkout whose amount identifies the CRM plan."""
    customer = {
        "name": customer_name[:50],
        "email": customer_email,
    }
    if customer_contact:
        customer["contact"] = customer_contact
    return _call("POST", "/payment_links", {
        "amount": int(amount_paise),
        "currency": "INR",
        "accept_partial": False,
        "reference_id": reference_id[:40],
        "description": description[:255],
        "customer": customer,
        "notify": {"sms": False, "email": False},
        "reminder_enable": False,
        "callback_url": callback_url,
        "callback_method": "get",
        "notes": notes,
    })


def create_customer(name: str, email: str) -> dict[str, Any]:
    return _call("POST", "/customers", {"name": name, "email": email, "fail_existing": "0"})


def create_subscription(plan_id: str, customer_id: str, notes: dict[str, str]) -> dict[str, Any]:
    return _call("POST", "/subscriptions", {
        "plan_id": plan_id, "customer_notify": 1, "total_count": 120,
        "notes": {**notes, "razorpay_customer_id": customer_id},
    })


def update_subscription(subscription_id: str, plan_id: str) -> dict[str, Any]:
    """Move an active subscription to another plan immediately.

    Razorpay applies its own proration and returns an error for payment methods
    that do not support subscription updates; callers surface that error rather
    than granting CRM access locally.
    """
    return _call("PATCH", f"/subscriptions/{subscription_id}", {
        "plan_id": plan_id,
        "schedule_change_at": "now",
        "customer_notify": True,
    })


def cancel_subscription(subscription_id: str, cancel_at_cycle_end: bool = True) -> dict[str, Any]:
    return _call("POST", f"/subscriptions/{subscription_id}/cancel", {
        "cancel_at_cycle_end": 1 if cancel_at_cycle_end else 0,
    })


def list_payments(created_from: int, created_to: int, count: int = 100) -> list[dict[str, Any]]:
    query = urlencode({"from": int(created_from), "to": int(created_to), "count": min(100, max(1, int(count)))})
    return _call("GET", f"/payments?{query}").get("items", [])


def fetch_payment(payment_id: str) -> dict[str, Any]:
    return _call("GET", f"/payments/{payment_id}")


def verify_webhook(payload: bytes, signature: str) -> bool:
    secret = (os.getenv("RAZORPAY_WEBHOOK_SECRET") or "").strip()
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
