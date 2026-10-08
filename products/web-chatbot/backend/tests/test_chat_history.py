import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

import routers.chat as chat_module
from database import SessionLocal
from main import app
from models import Agent, Conversation, Lead, Message, PasswordResetToken, Tenant, TokenUsage, User
from rate_limit import auth_limiter, chat_limiter


class ChatHistoryTests(unittest.TestCase):
    """GET /api/chat/history -- lets the website widget redraw a returning
    visitor's conversation after a reload. Hits the real configured database
    (see test_session_revocation.py's docstring), so rows are cleaned up in
    tearDown.
    """

    def setUp(self):
        auth_limiter._buckets.clear()
        chat_limiter._buckets.clear()
        self.client = TestClient(app)
        self.emails = []
        self.tenant_id, self.widget_key, self.headers = self._signup()
        self.agent_id = self._create_agent(self.headers, "website")
        self.visitor_id = f"v-{uuid.uuid4().hex}"

    def tearDown(self):
        db = SessionLocal()
        try:
            for email in self.emails:
                user = db.scalar(select(User).where(User.email == email))
                if user is None:
                    continue
                tenant_id = user.tenant_id
                db.query(TokenUsage).filter(TokenUsage.tenant_id == tenant_id).delete()
                db.query(Message).filter(Message.tenant_id == tenant_id).delete()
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

    def _signup(self):
        email = f"chat-history-{uuid.uuid4().hex}@example.com"
        self.emails.append(email)
        resp = self.client.post(
            "/api/auth/signup",
            json={"business_name": "History Co", "email": email, "password": "TestPassw0rd!"},
        )
        self.assertEqual(resp.status_code, 201)
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == email))
            tenant = db.get(Tenant, user.tenant_id)
            return tenant.id, tenant.widget_key, {"Authorization": f"Bearer {resp.json()['access_token']}"}
        finally:
            db.close()

    def _create_agent(self, headers, channel):
        resp = self.client.post("/api/agents", json={"name": "Agent", "channel": channel, "tone": "friendly"}, headers=headers)
        self.assertEqual(resp.status_code, 201)
        return resp.json()["id"]

    def _seed_conversation(self, agent_id, visitor_id, channel, texts):
        """Inserts a conversation directly -- going through POST /api/chat
        would also run lead-intelligence extraction against the AI provider."""
        db = SessionLocal()
        try:
            conversation = Conversation(tenant_id=self.tenant_id, agent_id=agent_id, channel=channel, visitor_id=visitor_id)
            db.add(conversation)
            db.flush()
            start = datetime.now(timezone.utc).replace(tzinfo=None)
            for i, text in enumerate(texts):
                db.add(
                    Message(
                        conversation_id=conversation.id,
                        tenant_id=self.tenant_id,
                        sender="visitor" if i % 2 == 0 else "agent",
                        text=text,
                        created_at=start + timedelta(seconds=i),
                    )
                )
            db.commit()
        finally:
            db.close()

    def _history(self, agent_id=None, widget_key=None, visitor_id=None):
        return self.client.get(
            "/api/chat/history",
            params={
                "agent_id": agent_id or self.agent_id,
                "widget_key": widget_key or self.widget_key,
                "visitor_id": visitor_id or self.visitor_id,
            },
            headers={"Origin": "http://localhost"},
        )

    def test_returns_conversation_in_chronological_order(self):
        self._seed_conversation(self.agent_id, self.visitor_id, "website", ["Hi 😀", "Hello!", "Prices?", "From $10."])
        resp = self._history()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            [{"sender": m["sender"], "text": m["text"]} for m in resp.json()["messages"]],
            [
                {"sender": "visitor", "text": "Hi 😀"},
                {"sender": "agent", "text": "Hello!"},
                {"sender": "visitor", "text": "Prices?"},
                {"sender": "agent", "text": "From $10."},
            ],
        )

    def test_returns_only_the_most_recent_messages(self):
        texts = [f"message {i}" for i in range(chat_module.WIDGET_HISTORY_LIMIT + 5)]
        self._seed_conversation(self.agent_id, self.visitor_id, "website", texts)
        messages = self._history().json()["messages"]
        self.assertEqual(len(messages), chat_module.WIDGET_HISTORY_LIMIT)
        self.assertEqual(messages[0]["text"], "message 5")
        self.assertEqual(messages[-1]["text"], texts[-1])

    def test_unknown_visitor_gets_empty_history(self):
        self._seed_conversation(self.agent_id, self.visitor_id, "website", ["Hi", "Hello!"])
        resp = self._history(visitor_id=f"v-{uuid.uuid4().hex}")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["messages"], [])

    def test_invalid_widget_key_is_rejected(self):
        self.assertEqual(self._history(widget_key="not-a-real-key").status_code, 404)

    def test_other_tenants_agent_is_not_found(self):
        _other_tenant, other_key, _headers = self._signup()
        self._seed_conversation(self.agent_id, self.visitor_id, "website", ["Hi", "Hello!"])
        self.assertEqual(self._history(widget_key=other_key).status_code, 404)

    def test_non_website_channels_are_never_served(self):
        # On WhatsApp the visitor_id is the customer's phone number -- this
        # endpoint must not become a way to read DMs by guessing numbers.
        whatsapp_agent = self._create_agent(self.headers, "whatsapp")
        phone = "919876543210"
        self._seed_conversation(whatsapp_agent, phone, "whatsapp", ["private message", "reply"])
        resp = self._history(agent_id=whatsapp_agent, visitor_id=phone)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["messages"], [])

    def test_callable_cross_origin_from_customer_websites(self):
        # The widget runs on the customer's own site, so this must carry the
        # same open CORS policy as POST /api/chat.
        origin = "https://customer-site.com"
        patched = self.client.patch(
            f"/api/agents/{self.agent_id}", json={"allowed_domains": ["customer-site.com"]}, headers=self.headers
        )
        self.assertEqual(patched.status_code, 200)
        resp = self.client.get(
            "/api/chat/history",
            params={"agent_id": self.agent_id, "widget_key": self.widget_key, "visitor_id": self.visitor_id},
            headers={"Origin": origin},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get("access-control-allow-origin"), origin)

    def test_dashboard_test_chat_is_not_served(self):
        # Dashboard "test chat" conversations use channel "test", not the
        # agent's channel, so they must not leak through the public endpoint.
        self._seed_conversation(self.agent_id, self.visitor_id, "test", ["internal test", "reply"])
        self.assertEqual(self._history().json()["messages"], [])


if __name__ == "__main__":
    unittest.main()
