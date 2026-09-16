import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-rate-limit-secret"
os.environ["JWT_SECRET_KEY"] = "test-rate-limit-jwt-secret"

from app import create_app
from extensions import db
from models import Tenant


class LoginRateLimitTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        # TESTING must stay False here -- routes/auth.py exempts the rate
        # limiter when TESTING is truthy so the rest of the suite (which
        # sets TESTING=True) isn't throttled by unrelated repeated calls.
        self.app.config.update(TESTING=False, AUTH_LOGIN_RATE_LIMIT="3 per minute")
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_repeated_failed_logins_are_rate_limited(self):
        payload = {"email": "nobody@example.com", "password": "wrong", "login_type": "staff"}

        statuses = [self.client.post("/api/auth/login", json=payload).status_code for _ in range(3)]
        self.assertTrue(all(status == 401 for status in statuses))

        limited = self.client.post("/api/auth/login", json=payload)
        self.assertEqual(limited.status_code, 429)

    def test_other_auth_routes_keep_their_own_limit_bucket(self):
        payload = {"email": "nobody@example.com", "password": "wrong", "login_type": "staff"}
        for _ in range(4):
            self.client.post("/api/auth/login", json=payload)

        response = self.client.post("/api/auth/verify-otp", json={"challenge_id": "missing", "otp": "000000"})
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
