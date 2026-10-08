import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from database import SessionLocal
from main import app
from models import Conversation, Lead, Message
from rate_limit import auth_limiter

T0 = datetime(2026, 10, 1, 9, 0, 0)


class ConversationsApiTests(unittest.TestCase):
    def signup(self, name):
        res = self.client.post(
            "/api/auth/signup",
            json={"business_name": name, "email": f"conv-{uuid.uuid4().hex}@example.com", "password": "Passw0rd!x"},
        )
        headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
        tenant_id = self.client.get("/api/auth/tenant", headers=headers).json()["id"]
        return headers, tenant_id

    def agent(self, headers, channel="website"):
        return self.client.post("/api/agents", json={"name": f"{channel} bot", "channel": channel, "tone": "x"}, headers=headers).json()["id"]

    def make(self, tenant_id, agent_id, channel, visitor, messages, *, lead=None, handoff=False):
        """messages: [(sender, text, minutes_after_T0)]"""
        with SessionLocal() as db:
            conv = Conversation(tenant_id=tenant_id, agent_id=agent_id, channel=channel, visitor_id=visitor, created_at=T0)
            if handoff:
                conv.handoff_requested_at = T0 + timedelta(minutes=1)
                conv.handoff_reason = "Wants a refund"
            db.add(conv)
            db.flush()
            for sender, text, minutes in messages:
                db.add(Message(conversation_id=conv.id, tenant_id=tenant_id, sender=sender, text=text, created_at=T0 + timedelta(minutes=minutes)))
            if lead:
                db.add(Lead(tenant_id=tenant_id, conversation_id=conv.id, channel=channel, stage="New", **lead))
            db.commit()
            return conv.id

    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        self.h1, self.t1 = self.signup("Shop One")
        self.h2, self.t2 = self.signup("Shop Two")
        self.web = self.agent(self.h1, "website")
        self.wa = self.agent(self.h1, "whatsapp")
        self.web_conv = self.make(self.t1, self.web, "website", "v-abcd1234", [
            ("visitor", "What does the Goa package cost?", 0),
            ("agent", "Goa starts from Rs. 14,500 per person.", 1),
        ], lead={"name": "Priya Nair", "phone": "+919876543210", "lead_score": "Hot"})
        self.wa_conv = self.make(self.t1, self.wa, "whatsapp", "919800000000", [
            ("visitor", "I want a refund for my booking", 10),
            ("agent", "I am sorry to hear that. Our team will help you.", 11),
            ("visitor", "Thanks, please call me", 12),
        ], handoff=True)
        self.other = self.make(self.t2, self.agent(self.h2), "website", "v-other", [("visitor", "secret goa question", 5)])

    def list(self, **params):
        res = self.client.get("/api/conversations", params=params, headers=self.h1)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def test_lists_newest_conversation_first_with_preview_and_labels(self):
        data = self.list()
        self.assertEqual(data["total"], 2)
        first, second = data["items"]
        self.assertEqual(first["id"], self.wa_conv)  # last message at +12 min beats +1 min
        self.assertEqual(first["visitor_label"], "+919800000000")
        self.assertEqual(first["last_message"], {"sender": "visitor", "text": "Thanks, please call me", "human": False})
        self.assertEqual((first["message_count"], first["needs_human"], first["lead"]), (3, True, None))
        self.assertEqual(second["visitor_label"], "Priya Nair")  # the lead's name wins
        self.assertEqual(second["lead"]["lead_score"], "Hot")
        self.assertEqual(second["last_message"]["sender"], "agent")
        # "started" is the first message's time (UTC), not the conversation row's own created_at
        self.assertTrue(first["started_at"].startswith("2026-10-01T09:10"))
        self.assertTrue(second["started_at"].startswith("2026-10-01T09:00"))
        detail = self.client.get(f"/api/conversations/{self.wa_conv}", headers=self.h1).json()
        self.assertTrue(detail["started_at"].startswith("2026-10-01T09:10"))

    def test_filters_by_channel_needs_human_and_search(self):
        self.assertEqual([i["id"] for i in self.list(channel="website")["items"]], [self.web_conv])
        self.assertEqual([i["id"] for i in self.list(needs_human="true")["items"]], [self.wa_conv])
        self.assertEqual([i["id"] for i in self.list(q="goa package")["items"]], [self.web_conv])  # message text
        self.assertEqual([i["id"] for i in self.list(q="priya")["items"]], [self.web_conv])  # lead name
        self.assertEqual([i["id"] for i in self.list(q="98765")["items"]], [self.web_conv])  # lead phone
        self.assertEqual(self.list(q="no such thing")["total"], 0)
        self.assertEqual(self.list(q="%")["total"], 0)  # wildcards are matched literally
        res = self.client.get("/api/conversations", params={"channel": "fax"}, headers=self.h1)
        self.assertEqual(res.status_code, 422)

    def test_pagination(self):
        page = self.list(limit=1, offset=1)
        self.assertEqual((page["total"], len(page["items"]), page["items"][0]["id"]), (2, 1, self.web_conv))

    def test_dashboard_test_chats_are_hidden(self):
        self.make(self.t1, self.web, "test", "test-1", [("visitor", "just testing", 30)])
        self.assertEqual(self.list()["total"], 2)

    def test_transcript_is_in_order_with_handoff_and_lead_details(self):
        detail = self.client.get(f"/api/conversations/{self.wa_conv}", headers=self.h1).json()
        self.assertEqual([(m["sender"], m["text"]) for m in detail["messages"]], [
            ("visitor", "I want a refund for my booking"),
            ("agent", "I am sorry to hear that. Our team will help you."),
            ("visitor", "Thanks, please call me"),
        ])
        self.assertTrue(detail["needs_human"])
        self.assertEqual(detail["handoff_reason"], "Wants a refund")
        self.assertFalse(detail["messages_truncated"])
        with_lead = self.client.get(f"/api/conversations/{self.web_conv}", headers=self.h1).json()
        self.assertEqual(with_lead["lead"]["name"], "Priya Nair")

    def test_another_business_can_never_see_these_conversations(self):
        ids = [i["id"] for i in self.client.get("/api/conversations", headers=self.h2).json()["items"]]
        self.assertEqual(ids, [self.other])
        self.assertEqual(self.client.get(f"/api/conversations/{self.wa_conv}", headers=self.h2).status_code, 404)
        self.assertEqual(self.client.get(f"/api/conversations/{self.other}", headers=self.h1).status_code, 404)
        self.assertEqual([i["id"] for i in self.client.get("/api/conversations", params={"q": "goa"}, headers=self.h2).json()["items"]], [self.other])

    def test_requires_login(self):
        self.assertEqual(self.client.get("/api/conversations").status_code, 401)
        self.assertEqual(self.client.get(f"/api/conversations/{self.web_conv}").status_code, 401)


if __name__ == "__main__":
    unittest.main()
