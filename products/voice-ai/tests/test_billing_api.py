"""Tests for app.api.billing — Razorpay subscription checkout, cancellation,
and the signature-verified webhook receiver. Follows this codebase's
established convention (test_tenant_update.py,
test_rag_api_workspace_restriction.py) of calling route functions directly
with a MagicMock db rather than spinning up a TestClient."""

import asyncio
import hashlib
import hmac
import json
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import billing
from app.services.razorpay_service import RazorpayNotConfiguredError


class _FakeRequest:
    def __init__(self, body: bytes, headers: dict):
        self._body = body
        self.headers = headers

    async def body(self):
        return self._body


def _run(coro):
    return asyncio.run(coro)


class ListPlansAndSubscriptionTests(unittest.TestCase):
    def test_list_plans_returns_active_plans(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchall.return_value = [{"code": "starter", "name": "Starter"}]

        result = billing.list_plans(admin={"tenant_id": 1}, db=db)
        self.assertEqual("starter", result[0]["code"])
        self.assertEqual(29900, result[0]["phone_number_price_paise"])
        self.assertIn("checkout_enabled", result[0])
        self.assertIn("WHERE is_active=TRUE", cursor.execute.call_args.args[0])

    def test_get_subscription_combines_org_and_latest_subscription_row(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.side_effect = [
            {"plan_code": "growth", "subscription_status": "active", "current_period_end": "2026-09-01"},
            {"cancel_at_period_end": True},
            None,  # no Payment Page payment
        ]

        result = billing.get_subscription(admin={"tenant_id": 1}, db=db)
        self.assertEqual("growth", result.plan_code)
        self.assertEqual("active", result.subscription_status)
        self.assertTrue(result.cancel_at_period_end)

    def test_get_subscription_missing_tenant_raises_404(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.return_value = None

        with self.assertRaises(HTTPException) as raised:
            billing.get_subscription(admin={"tenant_id": 1}, db=db)
        self.assertEqual(404, raised.exception.status_code)


class CreateCheckoutTests(unittest.TestCase):
    def test_unknown_or_unconfigured_plan_raises_422(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.return_value = None

        with self.assertRaises(HTTPException) as raised:
            billing.create_checkout(
                billing.CheckoutRequest(plan_code="nonexistent"),
                admin={"tenant_id": 1, "email": "a@b.com"},
                db=db,
            )
        self.assertEqual(422, raised.exception.status_code)

    def test_creates_razorpay_customer_when_org_has_none_yet(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchall.return_value = []  # no unpaid checkouts
        cursor.fetchone.side_effect = [
            {"razorpay_plan_id": "plan_abc"},
            None,  # no live subscription
            {"razorpay_customer_id": None, "name": "Acme Corp"},
        ]
        with (
            patch.object(billing.razorpay_service, "create_customer", return_value={"id": "cust_1"}) as create_customer,
            patch.object(billing.razorpay_service, "create_subscription", return_value={"id": "sub_1", "status": "created"}),
            patch.object(billing.razorpay_service, "key_id", return_value="rzp_test_x"),
        ):
            result = billing.create_checkout(
                billing.CheckoutRequest(plan_code="growth"),
                admin={"tenant_id": 1, "id": 7, "email": "a@b.com"},
                db=db,
            )
        create_customer.assert_called_once_with(name="Acme Corp", email="a@b.com")
        self.assertEqual("sub_1", result.razorpay_subscription_id)
        self.assertEqual("rzp_test_x", result.razorpay_key_id)
        db.commit.assert_called_once()

    def test_reuses_existing_razorpay_customer(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchall.return_value = []  # no unpaid checkouts
        cursor.fetchone.side_effect = [
            {"razorpay_plan_id": "plan_abc"},
            None,  # no live subscription
            {"razorpay_customer_id": "cust_existing", "name": "Acme Corp"},
        ]
        with (
            patch.object(billing.razorpay_service, "create_customer") as create_customer,
            patch.object(billing.razorpay_service, "create_subscription", return_value={"id": "sub_1", "status": "created"}) as create_subscription,
            patch.object(billing.razorpay_service, "key_id", return_value="rzp_test_x"),
        ):
            billing.create_checkout(
                billing.CheckoutRequest(plan_code="growth"),
                admin={"tenant_id": 1, "id": 7, "email": "a@b.com"},
                db=db,
            )
        create_customer.assert_not_called()
        create_subscription.assert_called_once_with("plan_abc", "cust_existing")

    def test_razorpay_not_configured_raises_503(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchall.return_value = []  # no unpaid checkouts
        cursor.fetchone.side_effect = [
            {"razorpay_plan_id": "plan_abc"},
            None,  # no live subscription
            {"razorpay_customer_id": "cust_existing", "name": "Acme Corp"},
        ]
        with patch.object(
            billing.razorpay_service, "create_subscription",
            side_effect=RazorpayNotConfiguredError("not configured"),
        ):
            with self.assertRaises(HTTPException) as raised:
                billing.create_checkout(
                    billing.CheckoutRequest(plan_code="growth"),
                    admin={"tenant_id": 1, "id": 7, "email": "a@b.com"},
                    db=db,
                )
        self.assertEqual(503, raised.exception.status_code)


class CancelSubscriptionTests(unittest.TestCase):
    def test_no_active_subscription_raises_404(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.return_value = None

        with self.assertRaises(HTTPException) as raised:
            billing.cancel_subscription(admin={"tenant_id": 1, "id": 7}, db=db)
        self.assertEqual(404, raised.exception.status_code)

    def test_cancels_via_razorpay_and_marks_cancel_at_period_end(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.side_effect = [
            {"razorpay_subscription_id": "sub_1"},
            {"plan_code": "growth", "subscription_status": "active", "current_period_end": None},
            {"cancel_at_period_end": True},
            None,  # no Payment Page payment
        ]
        with patch.object(billing.razorpay_service, "cancel_subscription") as cancel:
            billing.cancel_subscription(admin={"tenant_id": 1, "id": 7}, db=db)
        cancel.assert_called_once_with("sub_1")
        db.commit.assert_called_once()


class WebhookTests(unittest.TestCase):
    def _signed_request(self, payload: dict, secret: str = "whsec") -> _FakeRequest:
        raw = json.dumps(payload).encode()
        signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        return _FakeRequest(raw, {"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": payload.get("id", "")})

    def test_invalid_signature_raises_403(self):
        db = MagicMock()
        request = _FakeRequest(b'{"event":"x"}', {"X-Razorpay-Signature": "bad"})
        with patch.dict("os.environ", {"RAZORPAY_WEBHOOK_SECRET": "whsec"}):
            with self.assertRaises(HTTPException) as raised:
                _run(billing.razorpay_webhook(request, db=db))
        self.assertEqual(403, raised.exception.status_code)

    def test_duplicate_event_is_ignored(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.return_value = {"1": 1}
        payload = {"id": "evt_1", "event": "subscription.activated"}
        request = self._signed_request(payload)

        with patch.dict("os.environ", {"RAZORPAY_WEBHOOK_SECRET": "whsec"}):
            result = _run(billing.razorpay_webhook(request, db=db))
        self.assertEqual({"status": "duplicate_ignored"}, result)

    def test_valid_subscription_event_updates_subscription_and_tenant(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.side_effect = [None, {"tenant_id": 9, "plan_code": "growth"}]
        payload = {
            "id": "evt_2",
            "event": "subscription.activated",
            "payload": {"subscription": {"entity": {
                "id": "sub_1", "status": "active",  # Razorpay subscription status (not the event name)
                "current_start": 1700000000, "current_end": 1702592000,
            }}},
        }
        request = self._signed_request(payload)

        with patch.dict("os.environ", {"RAZORPAY_WEBHOOK_SECRET": "whsec"}):
            result = _run(billing.razorpay_webhook(request, db=db))

        self.assertEqual({"status": "processed"}, result)
        executed_sql = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(any("UPDATE subscriptions" in sql for sql in executed_sql))
        self.assertTrue(any("UPDATE tenants" in sql for sql in executed_sql))
        db.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()


# Payment entitlement tests isolate asynchronous notification delivery.
def setUpModule():
    global _notification_queue_patch
    _notification_queue_patch = patch("app.services.billing_notifications.safe_enqueue")
    _notification_queue_patch.start()

def tearDownModule():
    _notification_queue_patch.stop()
