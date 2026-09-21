"""Tests for app.api.razorpay_test -- the admin-only Razorpay TEST-mode page
API. Follows this codebase's convention (test_billing_api.py) of calling the
route functions directly rather than spinning up a TestClient."""

import hashlib
import hmac
import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.api import razorpay_test
from app.services import razorpay_test_service as service

TEST_KEY = "rzp_test_abc123"
TEST_SECRET = "test_secret_value"
ADMIN = {"tenant_id": 7, "role_code": "admin"}


def _signature(order_id, payment_id, secret=TEST_SECRET):
    return hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class RazorpayTestApiTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"RAZORPAY_KEY_ID": TEST_KEY, "RAZORPAY_KEY_SECRET": TEST_SECRET})
        env.start()
        self.addCleanup(env.stop)

    def test_routes_are_admin_only(self):
        from app.api.auth import current_admin
        for route in razorpay_test.router.routes:
            dependencies = [dep.call for dep in route.dependant.dependencies]
            self.assertIn(current_admin, dependencies, route.path)

    def test_config_reports_test_mode_without_leaking_secret(self):
        body = razorpay_test.config(admin=ADMIN)
        self.assertEqual(body, {"configured": True, "test_mode": True, "key_id": TEST_KEY})
        self.assertNotIn(TEST_SECRET, str(body))

    def test_live_keys_are_refused_and_hidden(self):
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_live_zzz"}):
            self.assertEqual(razorpay_test.config(admin=ADMIN)["key_id"], "")
            with patch.object(service.requests, "post") as post:
                with self.assertRaises(HTTPException) as ctx:
                    razorpay_test.create_order(razorpay_test.OrderRequest(), admin=ADMIN)
            self.assertEqual(ctx.exception.status_code, 403)
            post.assert_not_called()

    def test_missing_keys_return_503(self):
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "", "RAZORPAY_KEY_SECRET": ""}):
            with self.assertRaises(HTTPException) as ctx:
                razorpay_test.create_order(razorpay_test.OrderRequest(), admin=ADMIN)
        self.assertEqual(ctx.exception.status_code, 503)

    def test_create_order_calls_razorpay_with_bounded_amount(self):
        fake = FakeResponse(200, {"id": "order_X1", "amount": 2500, "currency": "INR"})
        with patch.object(service.requests, "post", return_value=fake) as post:
            body = razorpay_test.create_order(razorpay_test.OrderRequest(amount_paise=2500), admin=ADMIN)
        self.assertEqual(body, {"order_id": "order_X1", "amount": 2500, "currency": "INR", "key_id": TEST_KEY})
        self.assertEqual(post.call_args.kwargs["json"]["amount"], 2500)
        self.assertEqual(post.call_args.kwargs["auth"], (TEST_KEY, TEST_SECRET))

    def test_amount_defaults_and_is_bounded(self):
        self.assertEqual(service.normalize_amount_paise(None), 100)
        self.assertEqual(service.normalize_amount_paise("250"), 250)
        for bad in (99, 50_001, "abc", 100.5, True, -5):
            with self.assertRaises(service.RazorpayTestError, msg=repr(bad)):
                service.normalize_amount_paise(bad)

    def test_razorpay_failure_is_502_without_upstream_detail(self):
        upstream = FakeResponse(401, {"error": {"description": "secret detail"}})
        with patch.object(service.requests, "post", return_value=upstream):
            with self.assertRaises(HTTPException) as ctx:
                razorpay_test.create_order(razorpay_test.OrderRequest(), admin=ADMIN)
        self.assertEqual(ctx.exception.status_code, 502)
        self.assertNotIn("secret detail", str(ctx.exception.detail))

    def test_verify_accepts_only_a_correct_signature(self):
        good = razorpay_test.VerifyRequest(
            razorpay_order_id="order_X1",
            razorpay_payment_id="pay_Y2",
            razorpay_signature=_signature("order_X1", "pay_Y2"),
        )
        summary = FakeResponse(200, {"status": "captured", "method": "card", "amount": 100, "currency": "INR"})
        with patch.object(service.requests, "get", return_value=summary):
            body = razorpay_test.verify(good, admin=ADMIN)
        self.assertTrue(body["verified"])
        self.assertEqual(body["payment"]["status"], "captured")
        for bad in (
            good.model_copy(update={"razorpay_signature": _signature("order_X1", "pay_OTHER")}),
            good.model_copy(update={"razorpay_signature": _signature("order_X1", "pay_Y2", "another")}),
            razorpay_test.VerifyRequest(),
        ):
            with self.assertRaises(HTTPException) as ctx:
                razorpay_test.verify(bad, admin=ADMIN)
            self.assertEqual(ctx.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
