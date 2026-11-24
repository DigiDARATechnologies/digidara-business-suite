"""Minimal Razorpay client over its REST API (no SDK dependency).

Credentials come from services.billing_config (RZP_* first, then
BILLING_RAZORPAY_*, then RAZORPAY_*). This module never creates Razorpay
plans: subscription plan IDs are server settings (RZP_CRM_PLAN_*).
Secrets are never logged or returned to callers.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from datetime import datetime, timezone
from urllib.parse import urlencode
from typing import Any

import requests

from services import billing_config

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


def key_id() -> str:
    return billing_config.key_id()


def _key_secret() -> str:
    return billing_config.key_secret()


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
    return bool(key_id() and _key_secret())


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
            auth=(key_id(), _key_secret()),
        )
    except requests.RequestException as exc:
        raise RazorpayError("Could not reach Razorpay. Try again in a moment.") from exc
    try:
        data = response.json() if response.content else {}
    except ValueError:
        data = {}
    if response.status_code >= 400:
        detail = (data.get("error") or {}).get("description") if isinstance(data, dict) else None
        raise RazorpayError(detail or f"Razorpay error {response.status_code}")
    return data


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


def _timestamp(value: datetime) -> int:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return int(value.timestamp())


def create_subscription(plan_id: str, *, notes: dict[str, str], total_count: int,
                        start_at: datetime | None = None) -> dict[str, Any]:
    """Create an autopay subscription. Quantity is always 1 (flat workspace price)."""
    payload: dict[str, Any] = {
        "plan_id": plan_id,
        "quantity": 1,
        "total_count": int(total_count),
        "customer_notify": 1,
        "notes": {key: str(value)[:250] for key, value in notes.items()},
    }
    if start_at is not None:
        payload["start_at"] = _timestamp(start_at)
    return _call("POST", "/subscriptions", payload)


def fetch_subscription(subscription_id: str) -> dict[str, Any]:
    return _call("GET", f"/subscriptions/{subscription_id}")


def update_subscription(subscription_id: str, plan_id: str, schedule_change_at: str) -> dict[str, Any]:
    """Change the plan of a card subscription ("now" or "cycle_end").

    Razorpay rejects updates for UPI and e-mandate subscriptions; callers use
    the new-subscription change flow for those instead.
    """
    if schedule_change_at not in {"now", "cycle_end"}:
        raise ValueError("schedule_change_at must be 'now' or 'cycle_end'")
    return _call("PATCH", f"/subscriptions/{subscription_id}", {
        "plan_id": plan_id,
        "quantity": 1,
        "schedule_change_at": schedule_change_at,
        "customer_notify": 1,
    })


def cancel_subscription(subscription_id: str, cancel_at_cycle_end: bool = True) -> dict[str, Any]:
    return _call("POST", f"/subscriptions/{subscription_id}/cancel", {
        "cancel_at_cycle_end": 1 if cancel_at_cycle_end else 0,
    })


def fetch_invoice(invoice_id: str) -> dict[str, Any]:
    return _call("GET", f"/invoices/{invoice_id}")


def fetch_plan(plan_id: str) -> dict[str, Any]:
    """Read-only lookup, used to record a legacy subscription's own price."""
    return _call("GET", f"/plans/{plan_id}")


def list_payments(created_from: int, created_to: int, count: int = 100) -> list[dict[str, Any]]:
    query = urlencode({"from": int(created_from), "to": int(created_to), "count": min(100, max(1, int(count)))})
    return _call("GET", f"/payments?{query}").get("items", [])


def fetch_payment(payment_id: str) -> dict[str, Any]:
    return _call("GET", f"/payments/{payment_id}")


def _hmac_hex(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_webhook(payload: bytes, signature: str) -> bool:
    """X-Razorpay-Signature = HMAC-SHA256(raw body, webhook secret)."""
    secret = billing_config.webhook_secret()
    if not secret or not signature or not isinstance(payload, (bytes, bytearray)):
        return False
    return hmac.compare_digest(_hmac_hex(secret, bytes(payload)), str(signature))


def verify_subscription_payment(payment_id: str, subscription_id: str, signature: str) -> bool:
    """Checkout handler signature = HMAC-SHA256(payment_id|subscription_id, key secret)."""
    secret = _key_secret()
    if not (secret and payment_id and subscription_id and signature):
        return False
    message = f"{payment_id}|{subscription_id}".encode("utf-8")
    return hmac.compare_digest(_hmac_hex(secret, message), str(signature))
