import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

import routers.chat as chat_module
from ai_client import ChatReply, ChatUsage
from database import SessionLocal
from main import app
from models import Agent, Conversation, CrmOutboxEvent, Lead, Message, PasswordResetToken, Tenant, TokenUsage, User
from rate_limit import auth_limiter, chat_limiter, leads_limiter
from widget_domains import MAX_ALLOWED_DOMAINS, is_origin_allowed, normalize_domain


class NormalizeDomainTests(unittest.TestCase):
    def test_strips_scheme_path_port_www_and_case(self):
        for raw in ["myshop.com", "MyShop.com", "https://www.myshop.com/contact?x=1", "www.myshop.com:443", "  myshop.com  "]:
            self.assertEqual(normalize_domain(raw), "myshop.com", raw)

    def test_keeps_subdomains_other_than_www(self):
        self.assertEqual(normalize_domain("https://shop.myshop.co.in"), "shop.myshop.co.in")

    def test_rejects_non_domains(self):
        for raw in ["", "localhost", "myshop", "127.0.0.1", "my shop.com", "http://", "myshop.com4"]:
            self.assertIsNone(normalize_domain(raw), raw)


class IsOriginAllowedTests(unittest.TestCase):
    def test_exact_domain_and_subdomains_are_allowed(self):
        allowed = ["myshop.com"]
        self.assertTrue(is_origin_allowed("https://myshop.com", allowed))
        self.assertTrue(is_origin_allowed("https://www.myshop.com", allowed))
        self.assertTrue(is_origin_allowed("https://blog.myshop.com:8443", allowed))

    def test_other_and_lookalike_domains_are_rejected(self):
        allowed = ["myshop.com"]
        self.assertFalse(is_origin_allowed("https://othershop.com", allowed))
        self.assertFalse(is_origin_allowed("https://notmyshop.com", allowed))
        self.assertFalse(is_origin_allowed("https://myshop.com.evil.io", allowed))

    def test_missing_origin_is_rejected(self):
        self.assertFalse(is_origin_allowed(None, ["myshop.com"]))
        self.assertFalse(is_origin_allowed("null", ["myshop.com"]))

    def test_localhost_always_works_even_with_no_domains(self):
        self.assertTrue(is_origin_allowed("http://localhost:3000", None))
        self.assertTrue(is_origin_allowed("http://127.0.0.1:5500", []))

    def test_empty_list_blocks_real_websites(self):
        self.assertFalse(is_origin_allowed("https://myshop.com", None))
        self.assertFalse(is_origin_allowed("https://myshop.com", []))


class WidgetDomainEnforcementTests(unittest.TestCase):
    """End-to-end through the public widget endpoints. Hits the real
    configured database (see test_session_revocation.py), cleaned up in
    tearDown."""

    ALLOWED = "https://myshop.com"
    BLOCKED = "https://someone-else.com"

    def setUp(self):
        auth_limiter._buckets.clear()
        chat_limiter._buckets.clear()
        leads_limiter._buckets.clear()
        self.client = TestClient(app)
        self.email = f"widget-domains-{uuid.uuid4().hex}@example.com"
        signup = self.client.post(
            "/api/auth/signup",
            json={"business_name": "Domains Co", "email": self.email, "password": "TestPassw0rd!"},
        )
        self.assertEqual(signup.status_code, 201)
        self.headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}
        agent = self.client.post(
            "/api/agents",
            json={"name": "Web", "channel": "website", "tone": "friendly", "allowed_domains": ["https://www.MyShop.com/"]},
            headers=self.headers,
        )
        self.assertEqual(agent.status_code, 201)
        self.agent_id = agent.json()["id"]
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            self.widget_key = db.get(Tenant, user.tenant_id).widget_key
        finally:
            db.close()

    def tearDown(self):
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            if user is not None:
                tenant_id = user.tenant_id
                db.query(TokenUsage).filter(TokenUsage.tenant_id == tenant_id).delete()
                db.query(Message).filter(Message.tenant_id == tenant_id).delete()
                db.query(CrmOutboxEvent).filter(CrmOutboxEvent.tenant_id == tenant_id).delete()
                db.query(Lead).filter(Lead.tenant_id == tenant_id).delete()
                db.query(Conversation).filter(Conversation.tenant_id == tenant_id).delete()
                db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id).delete()
                db.query(Agent).filter(Agent.tenant_id == tenant_id).delete()
                db.delete(user)
                db.flush()
                db.query(Tenant).filter(Tenant.id == tenant_id).delete()
                db.commit()
        finally:
            db.close()

    def _config(self, origin):
        return self.client.get(
            f"/api/widget/{self.agent_id}/config", params={"key": self.widget_key}, headers={"Origin": origin} if origin else {}
        )

    def _chat(self, origin):
        with patch.object(chat_module, "_update_lead_intelligence"), \
                patch.object(chat_module, "_retrieve_knowledge", return_value=[]), \
                patch.object(chat_module, "generate_reply", return_value=ChatReply(text="hi", usage=ChatUsage(input_tokens=1, output_tokens=1))) as reply:
            resp = self.client.post(
                "/api/chat",
                json={"agent_id": self.agent_id, "widget_key": self.widget_key, "visitor_id": "v-test", "message": "hello"},
                headers={"Origin": origin},
            )
        return resp, reply

    def _history(self, origin):
        return self.client.get(
            "/api/chat/history",
            params={"agent_id": self.agent_id, "widget_key": self.widget_key, "visitor_id": "v-test"},
            headers={"Origin": origin},
        )

    def _lead(self, origin):
        return self.client.post(
            "/api/leads/capture",
            json={
                "agent_id": self.agent_id,
                "widget_key": self.widget_key,
                "visitor_id": "v-test",
                "answers": {"name": "Asha", "email": "asha@example.com", "phone": "+919876543210"},
            },
            headers={"Origin": origin},
        )

    def test_domains_are_stored_normalized(self):
        agent = self.client.get(f"/api/agents/{self.agent_id}", headers=self.headers).json()
        self.assertEqual(agent["allowed_domains"], ["myshop.com"])

    def test_allowed_site_can_use_every_widget_endpoint(self):
        self.assertEqual(self._config(self.ALLOWED).status_code, 200)
        resp, _ = self._chat("https://www.myshop.com")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._history(self.ALLOWED).status_code, 200)
        self.assertEqual(self._lead(self.ALLOWED).status_code, 201)

    def test_other_site_is_refused_everywhere_without_an_ai_call(self):
        self.assertEqual(self._config(self.BLOCKED).status_code, 403)
        resp, reply = self._chat(self.BLOCKED)
        self.assertEqual(resp.status_code, 403)
        reply.assert_not_called()
        self.assertEqual(self._history(self.BLOCKED).status_code, 403)
        self.assertEqual(self._lead(self.BLOCKED).status_code, 403)

    def test_blocked_response_is_readable_cross_origin(self):
        # The widget reads the 403 to hide itself, so it needs CORS headers.
        resp = self._config(self.BLOCKED)
        self.assertEqual(resp.headers.get("access-control-allow-origin"), self.BLOCKED)

    def test_request_without_origin_is_refused(self):
        self.assertEqual(self._config(None).status_code, 403)

    def test_localhost_works_for_testing(self):
        self.assertEqual(self._config("http://127.0.0.1:5500").status_code, 200)

    def test_removing_all_domains_blocks_the_live_site(self):
        resp = self.client.patch(f"/api/agents/{self.agent_id}", json={"allowed_domains": []}, headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self._config(self.ALLOWED).status_code, 403)

    def test_dashboard_test_chat_ignores_origin(self):
        with patch.object(chat_module, "_retrieve_knowledge", return_value=[]), \
                patch.object(chat_module, "generate_reply", return_value=ChatReply(text="hi", usage=ChatUsage(input_tokens=1, output_tokens=1))):
            resp = self.client.post(
                "/api/chat",
                json={"agent_id": self.agent_id, "visitor_id": "dash", "message": "hello"},
                headers={**self.headers, "Origin": self.BLOCKED},
            )
        self.assertEqual(resp.status_code, 200)

    def test_invalid_domain_is_rejected_with_a_clear_message(self):
        resp = self.client.patch(f"/api/agents/{self.agent_id}", json={"allowed_domains": ["not a domain"]}, headers=self.headers)
        self.assertEqual(resp.status_code, 422)
        self.assertIn("is not a valid website domain", resp.json()["detail"][0]["msg"])

    def test_domain_limit_is_enforced(self):
        too_many = [f"site{i}.com" for i in range(MAX_ALLOWED_DOMAINS + 1)]
        resp = self.client.patch(f"/api/agents/{self.agent_id}", json={"allowed_domains": too_many}, headers=self.headers)
        self.assertEqual(resp.status_code, 422)
        self.assertIn(f"up to {MAX_ALLOWED_DOMAINS} websites", resp.json()["detail"][0]["msg"])

    def test_duplicates_collapse_before_the_limit_applies(self):
        same = ["myshop.com", "www.myshop.com", "https://myshop.com/"] + [f"site{i}.com" for i in range(MAX_ALLOWED_DOMAINS - 1)]
        resp = self.client.patch(f"/api/agents/{self.agent_id}", json={"allowed_domains": same}, headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()["allowed_domains"]), MAX_ALLOWED_DOMAINS)


if __name__ == "__main__":
    unittest.main()
