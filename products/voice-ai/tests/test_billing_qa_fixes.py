"""QA 2026-10-06 (ClickUp, Usage & Billing):
- a plan was granted before any payment (card not entered / not completed);
- the same plan could be subscribed again and again;
- two plans could be "subscribed" at once, only one shown as current.
"""

import asyncio
import hashlib
import hmac
import json
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import billing


class _FakeRequest:
    def __init__(self, body, headers):
        self._body, self.headers = body, headers

    async def body(self):
        return self._body


def _webhook(status, event="subscription.authenticated"):
    payload = {"id": f"evt_{status}", "event": event, "payload": {"subscription": {"entity": {
        "id": "sub_1", "status": status, "current_start": 1700000000, "current_end": 1702592000,
    }}}}
    body = json.dumps(payload).encode()
    sig = hmac.new(b"whsec", body, hashlib.sha256).hexdigest()
    db = MagicMock()
    cursor = db.cursor.return_value
    cursor.fetchone.side_effect = [None, {"tenant_id": 9, "plan_code": "growth"}]
    with patch.dict("os.environ", {"RAZORPAY_WEBHOOK_SECRET": "whsec"}):
        asyncio.run(billing.razorpay_webhook(
            _FakeRequest(body, {"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": payload["id"]}), db=db,
        ))
    return [c.args for c in cursor.execute.call_args_list if c.args[0].lstrip().startswith("UPDATE tenants")]


class NoPlanBeforePaymentTests(unittest.TestCase):
    def test_card_entered_but_not_charged_grants_nothing(self):
        for status in ("created", "authenticated"):
            self.assertEqual(_webhook(status), [], status)

    def test_successful_payment_grants_the_plan(self):
        updates = _webhook("active", "subscription.activated")
        self.assertEqual(len(updates), 1)
        sql, params = updates[0]
        self.assertIn("subscription_status='active'", sql)
        self.assertEqual(params[0], "growth")

    def test_payment_trouble_marks_past_due_without_granting(self):
        for status in ("pending", "halted"):
            updates = _webhook(status, "subscription.pending")
            self.assertEqual(len(updates), 1, status)
            self.assertEqual(updates[0][1][0], "past_due")
            self.assertNotIn("plan_code=%s, o.monthly_call_limit", updates[0][0])


class OneLiveSubscriptionTests(unittest.TestCase):
    ADMIN = {"tenant_id": 1, "id": 7, "email": "a@b.com"}

    def test_second_checkout_is_refused_while_a_plan_is_live(self):
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.side_effect = [
            {"razorpay_plan_id": "plan_x"},
            {"razorpay_subscription_id": "sub_1", "plan_code": "starter", "status": "active", "plan_name": "Starter"},
        ]
        with patch.object(billing.razorpay_service, "create_subscription") as create:
            with self.assertRaises(HTTPException) as raised:
                billing.create_checkout(billing.CheckoutRequest(plan_code="growth"), admin=self.ADMIN, db=db)
        self.assertEqual(raised.exception.status_code, 409)
        self.assertIn("Starter", raised.exception.detail)
        create.assert_not_called()

    def test_unpaid_checkout_for_the_same_plan_is_reused(self):
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.side_effect = [{"razorpay_plan_id": "plan_x"}, None]
        cursor.fetchall.return_value = [{"razorpay_subscription_id": "sub_open", "plan_code": "growth"}]
        with patch.object(billing.razorpay_service, "create_subscription") as create, \
             patch.object(billing.razorpay_service, "key_id", return_value="rzp_test_x"):
            result = billing.create_checkout(billing.CheckoutRequest(plan_code="growth"), admin=self.ADMIN, db=db)
        self.assertEqual(result.razorpay_subscription_id, "sub_open")
        create.assert_not_called()

    def test_unpaid_checkout_for_another_plan_is_cancelled(self):
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.side_effect = [
            {"razorpay_plan_id": "plan_x"}, None, {"razorpay_customer_id": "cust_1", "name": "Acme"},
        ]
        cursor.fetchall.return_value = [{"razorpay_subscription_id": "sub_old", "plan_code": "starter"}]
        with patch.object(billing.razorpay_service, "cancel_subscription") as cancel, \
             patch.object(billing.razorpay_service, "create_subscription", return_value={"id": "sub_new", "status": "created"}), \
             patch.object(billing.razorpay_service, "key_id", return_value="rzp_test_x"):
            result = billing.create_checkout(billing.CheckoutRequest(plan_code="growth"), admin=self.ADMIN, db=db)
        cancel.assert_called_once_with("sub_old", cancel_at_cycle_end=False)
        self.assertEqual(result.razorpay_subscription_id, "sub_new")


if __name__ == "__main__":
    unittest.main()


# Payment entitlement tests isolate asynchronous notification delivery.
def setUpModule():
    global _notification_queue_patch
    _notification_queue_patch = patch("app.services.billing_notifications.safe_enqueue")
    _notification_queue_patch.start()

def tearDownModule():
    _notification_queue_patch.stop()
