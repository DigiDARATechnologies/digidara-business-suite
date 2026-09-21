import hashlib
import hmac
from unittest import mock

import pytest
from flask import Flask, g

from authorization import ROLE_PERMISSIONS
from routes.razorpay_test import razorpay_test_bp
from services import razorpay_test_service as service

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


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", TEST_KEY)
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", TEST_SECRET)
    app = Flask(__name__)
    app.config.update(TESTING=True)
    app.register_blueprint(razorpay_test_bp, url_prefix="/api/razorpay-test")

    @app.before_request
    def fake_auth():
        from flask import request
        role = request.headers.get("X-Test-Role", "COMPANY_ADMIN")
        g.user_id = 7
        g.permissions = frozenset(ROLE_PERMISSIONS.get(role, set()))

    return app.test_client()


def test_only_company_admin_may_use_it(client):
    for method, path in (("get", "/api/razorpay-test/config"), ("post", "/api/razorpay-test/order"), ("post", "/api/razorpay-test/verify")):
        for role in ("EMPLOYEE", "HR_ADMIN"):
            assert getattr(client, method)(path, headers={"X-Test-Role": role}).status_code == 403


def test_config_reports_test_mode_without_leaking_secret(client):
    body = client.get("/api/razorpay-test/config").get_json()
    assert body["data"] == {"configured": True, "test_mode": True, "key_id": TEST_KEY}
    assert TEST_SECRET not in str(body)


def test_live_keys_are_refused(client, monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_live_zzz")
    assert client.get("/api/razorpay-test/config").get_json()["data"]["key_id"] == ""
    with mock.patch.object(service.requests, "post") as post:
        assert client.post("/api/razorpay-test/order", json={}).status_code == 403
    post.assert_not_called()


def test_missing_keys_return_503(client, monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "")
    assert client.post("/api/razorpay-test/order", json={}).status_code == 503


def test_create_order_calls_razorpay_with_bounded_amount(client):
    fake = FakeResponse(200, {"id": "order_X1", "amount": 2500, "currency": "INR"})
    with mock.patch.object(service.requests, "post", return_value=fake) as post:
        response = client.post("/api/razorpay-test/order", json={"amount_paise": 2500})
    assert response.status_code == 201
    assert response.get_json()["data"] == {"order_id": "order_X1", "amount": 2500, "currency": "INR", "key_id": TEST_KEY}
    assert post.call_args.kwargs["json"]["amount"] == 2500
    assert post.call_args.kwargs["auth"] == (TEST_KEY, TEST_SECRET)


@pytest.mark.parametrize("bad", [99, 50_001, "abc", 100.5, True, -5])
def test_amount_is_bounded(bad):
    with pytest.raises(service.RazorpayTestError):
        service.normalize_amount_paise(bad)


def test_amount_defaults_and_accepts_numeric_strings():
    assert service.normalize_amount_paise(None) == 100
    assert service.normalize_amount_paise("250") == 250


def test_razorpay_failure_is_502_without_upstream_detail(client):
    with mock.patch.object(service.requests, "post", return_value=FakeResponse(401, {"error": {"description": "secret detail"}})):
        response = client.post("/api/razorpay-test/order", json={})
    assert response.status_code == 502
    assert "secret detail" not in response.get_data(as_text=True)


def test_verify_accepts_only_a_correct_signature(client):
    good = {"razorpay_order_id": "order_X1", "razorpay_payment_id": "pay_Y2", "razorpay_signature": _signature("order_X1", "pay_Y2")}
    with mock.patch.object(service.requests, "get", return_value=FakeResponse(200, {"status": "captured", "method": "card", "amount": 100, "currency": "INR"})):
        ok = client.post("/api/razorpay-test/verify", json=good)
    assert ok.status_code == 200 and ok.get_json()["data"]["payment"]["status"] == "captured"
    assert client.post("/api/razorpay-test/verify", json=dict(good, razorpay_signature=_signature("order_X1", "pay_OTHER"))).status_code == 400
    assert client.post("/api/razorpay-test/verify", json=dict(good, razorpay_signature=_signature("order_X1", "pay_Y2", "another"))).status_code == 400
    assert client.post("/api/razorpay-test/verify", json={}).status_code == 400
