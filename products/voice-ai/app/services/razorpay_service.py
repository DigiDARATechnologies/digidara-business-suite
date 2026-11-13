"""Thin wrapper around the official Razorpay SDK.

Card capture happens entirely on Razorpay's own hosted Checkout widget --
this backend only ever sees a subscription/customer id and webhook
payloads, never raw card data.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any

import razorpay


class RazorpayNotConfiguredError(Exception):
    """RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET are not set."""


def _client() -> razorpay.Client:
    key_id = (os.getenv("RAZORPAY_KEY_ID") or "").strip()
    key_secret = (os.getenv("RAZORPAY_KEY_SECRET") or "").strip()
    if not key_id or not key_secret:
        raise RazorpayNotConfiguredError("RAZORPAY_KEY_ID/RAZORPAY_KEY_SECRET are not configured")
    return razorpay.Client(auth=(key_id, key_secret))


def key_id() -> str:
    """The publishable key id the frontend needs to open Checkout.js."""
    return (os.getenv("RAZORPAY_KEY_ID") or "").strip()


def create_plan(code: str, name: str, amount_paise: int) -> dict[str, Any]:
    """A monthly INR plan (scripts/sync_razorpay_plans.py). Razorpay plan
    amounts cannot change, so a new price always means a new plan."""
    return _client().plan.create({
        "period": "monthly",
        "interval": 1,
        "item": {"name": f"DigiDARA Voice AI {name}", "amount": amount_paise, "currency": "INR"},
        "notes": {"plan_code": code},
    })


def create_customer(name: str, email: str, gstin: str | None = None) -> dict[str, Any]:
    payload = {"name": name, "email": email, "fail_existing": "0"}
    if gstin:
        payload["gstin"] = gstin
    return _client().customer.create(payload)


def edit_customer(customer_id: str, *, gstin: str, name: str | None = None) -> dict[str, Any]:
    """Set the customer's GSTIN (shown on Razorpay invoices)."""
    payload: dict[str, Any] = {"gstin": gstin}
    if name:
        payload["name"] = name
    return _client().customer.edit(customer_id, payload)


def create_subscription(razorpay_plan_id: str, customer_id: str, total_count: int = 120,
                        notes: dict[str, Any] | None = None, start_at: int | None = None) -> dict[str, Any]:
    """total_count=120 (~10 years of monthly cycles) -- Razorpay subscriptions
    require a finite count; cancellation is handled via cancel_subscription,
    not by letting this run out."""
    payload = {
        "plan_id": razorpay_plan_id,
        "customer_notify": 1,
        "total_count": total_count,
        "notes": {"razorpay_customer_id": customer_id, **(notes or {})},
    }
    if start_at is not None:
        payload["start_at"] = start_at
    return _client().subscription.create(payload)


def create_order(amount_paise: int, receipt: str, notes: dict[str, Any]) -> dict[str, Any]:
    """One-time payment (extra-minute pack)."""
    return _client().order.create({"amount": amount_paise, "currency": "INR", "receipt": receipt, "notes": notes})


def cancel_subscription(razorpay_subscription_id: str, cancel_at_cycle_end: bool = True) -> dict[str, Any]:
    return _client().subscription.cancel(
        razorpay_subscription_id, {"cancel_at_cycle_end": 1 if cancel_at_cycle_end else 0}
    )


def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    """Mirrors the existing Plivo V3 HMAC check in app/api/plivo.py: verify
    before touching anything, return False (never raise) on any mismatch or
    misconfiguration so the caller can uniformly reject with 403.

    Implemented as raw HMAC-SHA256 (Razorpay's documented webhook algorithm)
    rather than via the SDK client, since verifying a webhook only needs the
    webhook secret -- it must not also require the unrelated payment API
    key/secret pair to be configured.
    """
    secret = (os.getenv("RAZORPAY_WEBHOOK_SECRET") or "").strip()
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def fetch_plan(plan_id: str) -> dict[str, Any]:
    return _client().plan.fetch(plan_id)


def fetch_subscription(subscription_id: str) -> dict[str, Any]:
    return _client().subscription.fetch(subscription_id)
