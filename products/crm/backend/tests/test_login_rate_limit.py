import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-rate-limit-secret"
os.environ["JWT_SECRET_KEY"] = "test-rate-limit-jwt-secret"

from app import create_app
from extensions import db
from models import AuthRateLimit, Tenant


class LoginRateLimitTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        # TESTING must stay False here -- routes/auth.py exempts the rate
        # limiter when TESTING is truthy so the rest of the suite (which
        # sets TESTING=True) isn't throttled by unrelated repeated calls.
        self.app.config.update(
            TESTING=False,
            AUTH_LOGIN_RATE_LIMIT="3 per minute",
            AUTH_LOGIN_ACCOUNT_RATE_LIMIT="3 per minute",
            AUTH_LOGIN_IP_RATE_LIMIT="30 per minute",
            AUTH_LOGIN_RATE_WINDOW_SECONDS=60,
            AUTH_LOGIN_PROXY_HOPS=0,
        )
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
        self.assertGreater(int(limited.headers["Retry-After"]), 0)

    def test_other_auth_routes_keep_their_own_limit_bucket(self):
        payload = {"email": "nobody@example.com", "password": "wrong", "login_type": "staff"}
        for _ in range(4):
            self.client.post("/api/auth/login", json=payload)

        response = self.client.post("/api/auth/verify-otp", json={"challenge_id": "missing", "otp": "000000"})
        self.assertEqual(response.status_code, 401)

    def test_ip_bucket_stops_username_rotation(self):
        self.app.config.update(
            AUTH_LOGIN_RATE_LIMIT="100 per minute",
            AUTH_LOGIN_ACCOUNT_RATE_LIMIT="100 per minute",
            AUTH_LOGIN_IP_RATE_LIMIT="3 per minute",
        )

        statuses = []
        for index in range(4):
            response = self.client.post(
                "/api/auth/login",
                json={"email": f"person{index}@example.com", "password": "wrong", "login_type": "staff"},
                environ_base={"REMOTE_ADDR": "198.51.100.10"},
            )
            statuses.append(response.status_code)

        self.assertEqual(statuses, [401, 401, 401, 429])

    def test_account_bucket_stops_source_ip_rotation(self):
        self.app.config.update(
            AUTH_LOGIN_RATE_LIMIT="100 per minute",
            AUTH_LOGIN_ACCOUNT_RATE_LIMIT="3 per minute",
            AUTH_LOGIN_IP_RATE_LIMIT="100 per minute",
        )
        payload = {"email": "target@example.com", "password": "wrong", "login_type": "staff"}

        statuses = [
            self.client.post(
                "/api/auth/login",
                json=payload,
                environ_base={"REMOTE_ADDR": f"198.51.100.{index}"},
            ).status_code
            for index in range(1, 5)
        ]

        self.assertEqual(statuses, [401, 401, 401, 429])

    def test_proxy_chain_uses_canonical_rightmost_trusted_address(self):
        self.app.config.update(
            AUTH_LOGIN_RATE_LIMIT="100 per minute",
            AUTH_LOGIN_ACCOUNT_RATE_LIMIT="100 per minute",
            AUTH_LOGIN_IP_RATE_LIMIT="2 per minute",
            AUTH_LOGIN_PROXY_HOPS=1,
        )

        statuses = []
        for spoofed in ("203.0.113.1", "203.0.113.2", "203.0.113.3"):
            response = self.client.post(
                "/api/auth/login",
                json={"email": f"{spoofed}@example.com", "password": "wrong", "login_type": "staff"},
                headers={"X-Forwarded-For": f"{spoofed}, 198.51.100.50"},
                environ_base={"REMOTE_ADDR": "172.20.0.1"},
            )
            statuses.append(response.status_code)

        self.assertEqual(statuses, [401, 401, 429])

    def test_expired_database_buckets_are_deleted(self):
        self.app.config.update(
            AUTH_LOGIN_RATE_LIMIT="100 per minute",
            AUTH_LOGIN_ACCOUNT_RATE_LIMIT="100 per minute",
            AUTH_LOGIN_IP_RATE_LIMIT="100 per minute",
        )
        payload = {"email": "cleanup@example.com", "password": "wrong", "login_type": "staff"}

        with patch("routes.auth.time.time", return_value=1000):
            self.client.post("/api/auth/login", json=payload)
        self.assertEqual(AuthRateLimit.query.count(), 3)

        with patch("routes.auth.time.time", return_value=1061):
            self.client.post("/api/auth/login", json=payload)

        self.assertEqual(AuthRateLimit.query.count(), 3)


if __name__ == "__main__":
    unittest.main()
