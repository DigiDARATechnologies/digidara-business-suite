"""Tests for the Razorpay TEST-mode page API (/api/razorpay-test/*)."""
import hashlib
import hmac
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET_KEY", "test-razorpay-jwt-secret")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient

import razorpay_test_service as service
from auth import AuthenticatedUser, current_user
from routers.razorpay_test import router

TEST_KEY = "rzp_test_abc123"
TEST_SECRET = "test_secret_value"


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
        self.env = patch.dict(os.environ, {"RAZORPAY_KEY_ID": TEST_KEY, "RAZORPAY_KEY_SECRET": TEST_SECRET})
        self.env.start()
        app = FastAPI()
        app.include_router(router)
        self.app = app
        self.client = TestClient(app)

    def tearDown(self):
        self.env.stop()

    def _login(self):
        self.app.dependency_overrides[current_user] = lambda: AuthenticatedUser(
            user_id="user-1234567890", tenant_id="t1", email="a@example.com", role="owner")

    def test_requires_authentication(self):
        for method, path in (("get", "/api/razorpay-test/config"), ("post", "/api/razorpay-test/order"), ("post", "/api/razorpay-test/verify")):
            self.assertEqual(getattr(self.client, method)(path).status_code, 401)

    def test_config_reports_test_mode_without_leaking_secret(self):
        self._login()
        body = self.client.get("/api/razorpay-test/config").json()
        self.assertEqual(body, {"configured": True, "test_mode": True, "key_id": TEST_KEY})
        self.assertNotIn(TEST_SECRET, str(body))

    def test_live_keys_are_refused(self):
        self._login()
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_live_zzz"}):
            self.assertEqual(self.client.get("/api/razorpay-test/config").json()["key_id"], "")
            with patch.object(service.httpx, "post") as post:
                self.assertEqual(self.client.post("/api/razorpay-test/order", json={}).status_code, 403)
            post.assert_not_called()

    def test_missing_keys_return_503(self):
        self._login()
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "", "RAZORPAY_KEY_SECRET": ""}):
            self.assertEqual(self.client.post("/api/razorpay-test/order", json={}).status_code, 503)

    def test_create_order_calls_razorpay_with_bounded_amount(self):
        self._login()
        fake = FakeResponse(200, {"id": "order_X1", "amount": 2500, "currency": "INR"})
        with patch.object(service.httpx, "post", return_value=fake) as post:
            response = self.client.post("/api/razorpay-test/order", json={"amount_paise": 2500})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {"order_id": "order_X1", "amount": 2500, "currency": "INR", "key_id": TEST_KEY})
        self.assertEqual(post.call_args.kwargs["json"]["amount"], 2500)
        self.assertEqual(post.call_args.kwargs["auth"], (TEST_KEY, TEST_SECRET))

    def test_amount_is_bounded(self):
        self.assertEqual(service.normalize_amount_paise(None), 100)
        self.assertEqual(service.normalize_amount_paise("250"), 250)
        for bad in (99, 50_001, "abc", 100.5, True, -5):
            with self.assertRaises(service.RazorpayTestError, msg=repr(bad)):
                service.normalize_amount_paise(bad)
        self._login()
        self.assertEqual(self.client.post("/api/razorpay-test/order", json={"amount_paise": 5}).status_code, 400)

    def test_razorpay_failure_is_502_without_upstream_detail(self):
        self._login()
        with patch.object(service.httpx, "post", return_value=FakeResponse(401, {"error": {"description": "secret detail"}})):
            response = self.client.post("/api/razorpay-test/order", json={})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("secret detail", response.text)

    def test_verify_accepts_only_a_correct_signature(self):
        self._login()
        good = {"razorpay_order_id": "order_X1", "razorpay_payment_id": "pay_Y2", "razorpay_signature": _signature("order_X1", "pay_Y2")}
        with patch.object(service.httpx, "get", return_value=FakeResponse(200, {"status": "captured", "method": "card", "amount": 100, "currency": "INR"})):
            ok = self.client.post("/api/razorpay-test/verify", json=good)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["payment"]["status"], "captured")
        self.assertEqual(self.client.post("/api/razorpay-test/verify", json=dict(good, razorpay_signature=_signature("order_X1", "pay_OTHER"))).status_code, 400)
        self.assertEqual(self.client.post("/api/razorpay-test/verify", json=dict(good, razorpay_signature=_signature("order_X1", "pay_Y2", "another"))).status_code, 400)
        self.assertEqual(self.client.post("/api/razorpay-test/verify", json={}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
