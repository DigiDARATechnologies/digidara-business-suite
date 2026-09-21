import hashlib
import hmac
import os
import unittest
from unittest import mock

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-razorpay-secret"
os.environ["JWT_SECRET_KEY"] = "test-razorpay-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import ActivityLog, Tenant, User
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


class RazorpayTestPageTests(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"RAZORPAY_KEY_ID": TEST_KEY, "RAZORPAY_KEY_SECRET": TEST_SECRET})
        self.env.start()
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()
        admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        staff = User(name="Staff", email="staff@example.com", role="staff", is_active=1, tenant_id=1)
        for user in (admin, staff):
            user.set_password("Passw0rd!123")
        db.session.add_all([admin, staff])
        db.session.commit()
        self.admin_headers = {"Authorization": f"Bearer {create_access_token(identity=str(admin.id))}"}
        self.staff_headers = {"Authorization": f"Bearer {create_access_token(identity=str(staff.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()
        self.env.stop()

    def test_endpoints_require_admin(self):
        for method, path in (("get", "/api/razorpay-test/config"), ("post", "/api/razorpay-test/order"), ("post", "/api/razorpay-test/verify")):
            self.assertEqual(getattr(self.client, method)(path).status_code, 401)
            self.assertEqual(getattr(self.client, method)(path, headers=self.staff_headers).status_code, 403)

    def test_config_reports_test_mode_without_leaking_the_secret(self):
        body = self.client.get("/api/razorpay-test/config", headers=self.admin_headers).get_json()
        self.assertEqual(body, {"configured": True, "test_mode": True, "key_id": TEST_KEY})
        self.assertNotIn(TEST_SECRET, str(body))

    def test_live_keys_are_refused_and_key_id_is_hidden(self):
        with mock.patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_live_zzz"}):
            config = self.client.get("/api/razorpay-test/config", headers=self.admin_headers).get_json()
            self.assertFalse(config["test_mode"])
            self.assertEqual(config["key_id"], "")
            with mock.patch.object(service.requests, "post") as post:
                response = self.client.post("/api/razorpay-test/order", json={}, headers=self.admin_headers)
            self.assertEqual(response.status_code, 403)
            post.assert_not_called()

    def test_missing_keys_return_503(self):
        with mock.patch.dict(os.environ, {"RAZORPAY_KEY_ID": "", "RAZORPAY_KEY_SECRET": ""}):
            response = self.client.post("/api/razorpay-test/order", json={}, headers=self.admin_headers)
        self.assertEqual(response.status_code, 503)

    def test_create_order_calls_razorpay_with_bounded_amount(self):
        fake = FakeResponse(200, {"id": "order_X1", "amount": 2500, "currency": "INR"})
        with mock.patch.object(service.requests, "post", return_value=fake) as post:
            response = self.client.post("/api/razorpay-test/order", json={"amount_paise": 2500}, headers=self.admin_headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json(), {"order_id": "order_X1", "amount": 2500, "currency": "INR", "key_id": TEST_KEY})
        self.assertEqual(post.call_args.kwargs["json"]["amount"], 2500)
        self.assertEqual(post.call_args.kwargs["auth"], (TEST_KEY, TEST_SECRET))
        self.assertEqual(ActivityLog.query.filter_by(action="razorpay_test_order").count(), 1)

    def test_amount_defaults_and_is_bounded(self):
        self.assertEqual(service.normalize_amount_paise(None), 100)
        for bad in (99, 50_001, "abc", 100.5, True, -5):
            with self.assertRaises(service.RazorpayTestError, msg=repr(bad)):
                service.normalize_amount_paise(bad)
        self.assertEqual(service.normalize_amount_paise("250"), 250)

    def test_razorpay_failure_is_a_502_without_leaking_upstream_body(self):
        with mock.patch.object(service.requests, "post", return_value=FakeResponse(401, {"error": {"description": "secret detail"}})):
            response = self.client.post("/api/razorpay-test/order", json={}, headers=self.admin_headers)
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("secret detail", response.get_data(as_text=True))

    def test_verify_accepts_a_correct_signature_only(self):
        good = {"razorpay_order_id": "order_X1", "razorpay_payment_id": "pay_Y2", "razorpay_signature": _signature("order_X1", "pay_Y2")}
        with mock.patch.object(service.requests, "get", return_value=FakeResponse(200, {"status": "captured", "method": "card", "amount": 100, "currency": "INR"})):
            ok = self.client.post("/api/razorpay-test/verify", json=good, headers=self.admin_headers)
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.get_json()["verified"])
        self.assertEqual(ok.get_json()["payment"]["status"], "captured")
        tampered = dict(good, razorpay_signature=_signature("order_X1", "pay_OTHER"))
        self.assertEqual(self.client.post("/api/razorpay-test/verify", json=tampered, headers=self.admin_headers).status_code, 400)
        wrong_secret = dict(good, razorpay_signature=_signature("order_X1", "pay_Y2", "another_secret"))
        self.assertEqual(self.client.post("/api/razorpay-test/verify", json=wrong_secret, headers=self.admin_headers).status_code, 400)
        self.assertEqual(self.client.post("/api/razorpay-test/verify", json={}, headers=self.admin_headers).status_code, 400)


if __name__ == "__main__":
    unittest.main()
