"""Razorpay TEST-mode helpers for the admin "Razorpay test" page.

Card/UPI capture happens entirely inside Razorpay's hosted Checkout widget --
this backend only creates an order (server side, with the secret) and later
verifies the signature Checkout returns. Anything that is not a `rzp_test_`
key is refused, so this page can never move real money.
"""
import hashlib
import hmac
import os

import requests

API_BASE = "https://api.razorpay.com/v1"
TEST_KEY_PREFIX = "rzp_test_"
MIN_AMOUNT_PAISE = 100        # Razorpay minimum order is Rs 1
MAX_AMOUNT_PAISE = 50_000     # Rs 500 ceiling -- this is a test page
DEFAULT_AMOUNT_PAISE = 100
REQUEST_TIMEOUT_SECONDS = 15


class RazorpayTestError(Exception):
    """Raised with a message that is safe to show to the admin user."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _credentials():
    key_id = (os.getenv("RAZORPAY_KEY_ID") or "").strip()
    key_secret = (os.getenv("RAZORPAY_KEY_SECRET") or "").strip()
    return key_id, key_secret


def status():
    key_id, key_secret = _credentials()
    configured = bool(key_id and key_secret)
    return {
        "configured": configured,
        "test_mode": key_id.startswith(TEST_KEY_PREFIX),
        # The key id is the publishable half; the secret is never returned.
        "key_id": key_id if key_id.startswith(TEST_KEY_PREFIX) else "",
    }


def _require_test_credentials():
    key_id, key_secret = _credentials()
    if not key_id or not key_secret:
        raise RazorpayTestError("Razorpay keys are not configured on the server.", 503)
    if not key_id.startswith(TEST_KEY_PREFIX):
        raise RazorpayTestError("Refusing to run: this page only works with Razorpay TEST keys (rzp_test_...).", 403)
    return key_id, key_secret


def normalize_amount_paise(value):
    if value is None or value == "":
        return DEFAULT_AMOUNT_PAISE
    if isinstance(value, bool):
        raise RazorpayTestError("Amount must be a whole number of paise.")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise RazorpayTestError("Amount must be a whole number of paise.")
    if not number.is_integer():
        raise RazorpayTestError("Amount must be a whole number of paise.")
    amount = int(number)
    if amount < MIN_AMOUNT_PAISE or amount > MAX_AMOUNT_PAISE:
        raise RazorpayTestError(
            f"Amount must be between {MIN_AMOUNT_PAISE} and {MAX_AMOUNT_PAISE} paise (Rs 1 - Rs 500)."
        )
    return amount


def create_order(amount_paise, receipt):
    key_id, key_secret = _require_test_credentials()
    try:
        response = requests.post(
            f"{API_BASE}/orders",
            auth=(key_id, key_secret),
            json={
                "amount": amount_paise,
                "currency": "INR",
                "receipt": receipt[:40],
                "notes": {"source": "digidara-voice-ai-razorpay-test"},
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException:
        raise RazorpayTestError("Could not reach Razorpay. Try again.", 502)
    if response.status_code != 200:
        raise RazorpayTestError("Razorpay rejected the order request. Check the test keys.", 502)
    order = response.json()
    return {
        "order_id": order["id"],
        "amount": order["amount"],
        "currency": order["currency"],
        "key_id": key_id,
    }


def verify_payment_signature(order_id, payment_id, signature):
    """HMAC-SHA256(order_id|payment_id) with the key secret, compared in
    constant time. Any missing input or missing secret is simply False."""
    _, key_secret = _credentials()
    if not (order_id and payment_id and signature and key_secret):
        return False
    expected = hmac.new(
        key_secret.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, str(signature))


def fetch_payment_summary(payment_id):
    """Best-effort status lookup for display; never raises."""
    try:
        key_id, key_secret = _require_test_credentials()
        response = requests.get(
            f"{API_BASE}/payments/{payment_id}",
            auth=(key_id, key_secret),
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        if response.status_code != 200:
            return None
        payment = response.json()
        return {
            "status": payment.get("status"),
            "method": payment.get("method"),
            "amount": payment.get("amount"),
            "currency": payment.get("currency"),
        }
    except (RazorpayTestError, requests.RequestException, ValueError):
        return None
