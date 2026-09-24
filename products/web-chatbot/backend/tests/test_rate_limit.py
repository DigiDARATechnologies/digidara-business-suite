import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from main import app
from rate_limit import CHAT_AGENT_LIMIT, CHAT_IP_LIMIT, LOGIN_ACCOUNT_LIMIT, LOGIN_IP_LIMIT, auth_limiter, chat_limiter


class RateLimitTests(unittest.TestCase):
    """Public-widget and auth abuse paths -- see the 'no rate limiting on
    public chat, lead capture, or authentication endpoints' bug board entry.
    Each test isolates one layer (IP or account/agent) by holding the other
    variable constant across requests, using X-Forwarded-For to simulate
    distinct source IPs without needing real distinct sockets.
    """

    def setUp(self):
        # The limiters are module-level singletons that live for the whole
        # test process -- clear buckets so no test's hits leak into another's.
        auth_limiter._buckets.clear()
        chat_limiter._buckets.clear()
        self.client = TestClient(app)

    def test_login_blocks_after_account_limit_even_across_different_ips(self):
        for i in range(LOGIN_ACCOUNT_LIMIT):
            resp = self.client.post(
                "/api/auth/login",
                json={"email": "abuse-account@example.com", "password": "wrong"},
                headers={"X-Forwarded-For": f"10.0.0.{i}"},
            )
            self.assertEqual(resp.status_code, 401)

        blocked = self.client.post(
            "/api/auth/login",
            json={"email": "abuse-account@example.com", "password": "wrong"},
            headers={"X-Forwarded-For": "10.0.0.99"},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("Retry-After", blocked.headers)

    def test_login_blocks_after_ip_limit_even_across_different_accounts(self):
        for i in range(LOGIN_IP_LIMIT):
            resp = self.client.post(
                "/api/auth/login",
                json={"email": f"someone-{i}@example.com", "password": "wrong"},
                headers={"X-Forwarded-For": "10.0.1.1"},
            )
            self.assertEqual(resp.status_code, 401)

        blocked = self.client.post(
            "/api/auth/login",
            json={"email": "yet-another-account@example.com", "password": "wrong"},
            headers={"X-Forwarded-For": "10.0.1.1"},
        )
        self.assertEqual(blocked.status_code, 429)

    def test_chat_blocks_after_agent_limit_even_across_different_ips(self):
        for i in range(CHAT_AGENT_LIMIT):
            resp = self.client.post(
                "/api/chat",
                json={"agent_id": "rate-limit-test-agent", "visitor_id": "v", "message": "hi", "widget_key": "bogus"},
                headers={"X-Forwarded-For": f"10.2.0.{i}"},
            )
            # A bogus widget_key 404s -- cheap and fails before any AI call,
            # but the rate-limit check runs before that resolution either way.
            self.assertEqual(resp.status_code, 404)

        blocked = self.client.post(
            "/api/chat",
            json={"agent_id": "rate-limit-test-agent", "visitor_id": "v", "message": "hi", "widget_key": "bogus"},
            headers={"X-Forwarded-For": "10.2.9.9"},
        )
        self.assertEqual(blocked.status_code, 429)

    def test_chat_blocks_after_ip_limit_even_across_different_agents(self):
        for i in range(CHAT_IP_LIMIT):
            resp = self.client.post(
                "/api/chat",
                json={"agent_id": f"agent-{i}", "visitor_id": "v", "message": "hi", "widget_key": "bogus"},
                headers={"X-Forwarded-For": "10.3.0.1"},
            )
            self.assertEqual(resp.status_code, 404)

        blocked = self.client.post(
            "/api/chat",
            json={"agent_id": "yet-another-agent", "visitor_id": "v", "message": "hi", "widget_key": "bogus"},
            headers={"X-Forwarded-For": "10.3.0.1"},
        )
        self.assertEqual(blocked.status_code, 429)


if __name__ == "__main__":
    unittest.main()
