"""The business replying from the dashboard: delivery per channel, the 24-hour window, human mode (the AI
stays quiet until "Resume AI"), live delivery to the website widget, and tenant isolation."""
import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

import ai_engine
from crypto_utils import encrypt_token
from database import SessionLocal
from fakes import completion, fake_llm
from main import app
from models import (
    Agent, Conversation, InstagramConnection, Message, MessengerConnection, WhatsAppConnection, WhatsAppOptOut,
)
from rate_limit import auth_limiter, chat_limiter, poll_limiter, reply_limiter


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class HumanReplyTests(unittest.TestCase):
    def setUp(self):
        for limiter in (auth_limiter, chat_limiter, poll_limiter, reply_limiter):
            limiter._buckets.clear()
        self.client = TestClient(app)
        self.h1, self.t1, self.u1 = self.signup("Shop One")
        self.h2, self.t2, _ = self.signup("Shop Two")
        self.web = self.agent(self.h1, "website")
        self.wa = self.agent(self.h1, "whatsapp")
        self.ig = self.agent(self.h1, "instagram")
        self.ms = self.agent(self.h1, "messenger")
        with SessionLocal() as db:
            db.add(WhatsAppConnection(tenant_id=self.t1, agent_id=self.wa, phone_number_id=uuid.uuid4().hex, waba_id="w", access_token=encrypt_token("t")))
            db.add(InstagramConnection(tenant_id=self.t1, agent_id=self.ig, ig_account_id=uuid.uuid4().hex, access_token=encrypt_token("t")))
            db.add(MessengerConnection(tenant_id=self.t1, agent_id=self.ms, page_id=uuid.uuid4().hex, page_access_token=encrypt_token("t")))
            db.commit()

    def signup(self, name):
        res = self.client.post("/api/auth/signup", json={"business_name": name, "email": f"hr-{uuid.uuid4().hex}@example.com", "password": "Passw0rd!x"})
        headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
        tenant_id = self.client.get("/api/auth/tenant", headers=headers).json()["id"]
        with SessionLocal() as db:  # Instagram/Messenger bots need the Pro plan
            from models import Tenant
            tenant = db.get(Tenant, tenant_id)
            tenant.plan, tenant.subscription_status = "pro", "active"
            db.commit()
        user_id = self.client.get("/api/auth/me", headers=headers)
        return headers, tenant_id, user_id.json().get("email")

    def agent(self, headers, channel):
        return self.client.post("/api/agents", json={"name": f"{channel} bot", "channel": channel, "tone": "x"}, headers=headers).json()["id"]

    def conversation(self, tenant_id, agent_id, channel, visitor, minutes_ago=1):
        with SessionLocal() as db:
            conv = Conversation(tenant_id=tenant_id, agent_id=agent_id, channel=channel, visitor_id=visitor)
            db.add(conv)
            db.flush()
            db.add(Message(conversation_id=conv.id, tenant_id=tenant_id, sender="visitor", text="hello, is anyone there?", created_at=now() - timedelta(minutes=minutes_ago)))
            db.commit()
            return conv.id

    def reply(self, conv_id, text="Hi, this is the team.", headers=None):
        return self.client.post(f"/api/conversations/{conv_id}/reply", json={"text": text}, headers=headers or self.h1)

    def detail(self, conv_id, headers=None):
        return self.client.get(f"/api/conversations/{conv_id}", headers=headers or self.h1).json()

    def stored(self, conv_id):
        with SessionLocal() as db:
            conv = db.get(Conversation, conv_id)
            msgs = list(db.scalars(select(Message).where(Message.conversation_id == conv_id).order_by(Message.created_at)))
            return conv.human_mode, [(m.sender, m.text, m.sent_by_user_id) for m in msgs]

    # ── delivery per channel ──────────────────────────────────────────────
    def test_whatsapp_reply_is_sent_stored_and_pauses_the_ai(self):
        conv = self.conversation(self.t1, self.wa, "whatsapp", "919800000000")
        self.assertTrue(self.detail(conv)["reply_allowed"])
        with patch("routers.whatsapp.send_whatsapp_text") as send:
            res = self.reply(conv, "  Your booking is confirmed.  ")
        self.assertEqual(res.status_code, 201)
        self.assertTrue(res.json()["message"]["human"])
        send.assert_called_once()
        self.assertEqual((send.call_args.kwargs["to"], send.call_args.kwargs["text"]), ("919800000000", "Your booking is confirmed."))

        human_mode, messages = self.stored(conv)
        self.assertTrue(human_mode)
        self.assertEqual(messages[-1][:2], ("agent", "Your booking is confirmed."))
        self.assertIsNotNone(messages[-1][2])  # who wrote it

        detail = self.detail(conv)
        self.assertTrue(detail["human_mode"])
        self.assertTrue(detail["messages"][-1]["human"])
        listed = self.client.get("/api/conversations", headers=self.h1).json()["items"][0]
        self.assertEqual((listed["human_mode"], listed["last_message"]["human"]), (True, True))

    def test_instagram_and_messenger_replies_use_their_own_senders(self):
        ig = self.conversation(self.t1, self.ig, "instagram", "ig-user-1")
        ms = self.conversation(self.t1, self.ms, "messenger", "ms-user-1")
        with patch("routers.instagram.send_instagram_text") as send_ig, patch("routers.messenger.send_messenger_text") as send_ms:
            self.assertEqual(self.reply(ig, "hi from IG").status_code, 201)
            self.assertEqual(self.reply(ms, "hi from FB").status_code, 201)
        self.assertEqual((send_ig.call_args.kwargs["recipient_id"], send_ig.call_args.kwargs["text"]), ("ig-user-1", "hi from IG"))
        self.assertEqual((send_ms.call_args.kwargs["recipient_id"], send_ms.call_args.kwargs["text"]), ("ms-user-1", "hi from FB"))

    # ── the AI and the human never both answer ────────────────────────────
    def test_after_a_reply_the_ai_stays_quiet_until_resume(self):
        conv = self.conversation(self.t1, self.wa, "whatsapp", "919800000001")
        with patch("routers.whatsapp.send_whatsapp_text"):
            self.reply(conv)

        def ask():
            with SessionLocal() as db:
                agent = db.get(Agent, self.wa)
                conversation = db.get(Conversation, conv)
                with fake_llm(completion("AI answer")) as llm:
                    result = ai_engine.generate_agent_reply(db, agent, conversation, "and the price?", "whatsapp")
                return result, llm

        quiet, llm = ask()
        llm.assert_not_called()
        self.assertIsNone(quiet.text)

        resumed = self.client.post(f"/api/conversations/{conv}/human-mode", json={"enabled": False}, headers=self.h1)
        self.assertEqual(resumed.json(), {"human_mode": False})
        talking, llm = ask()
        self.assertEqual(talking.text, "AI answer")
        llm.assert_called()

    def test_take_over_without_sending_pauses_the_ai_too(self):
        conv = self.conversation(self.t1, self.wa, "whatsapp", "919800000002")
        self.assertEqual(self.client.post(f"/api/conversations/{conv}/human-mode", json={"enabled": True}, headers=self.h1).json(), {"human_mode": True})
        self.assertTrue(self.stored(conv)[0])

    # ── rules each channel imposes ────────────────────────────────────────
    def test_replying_after_24_hours_is_refused_and_nothing_is_sent(self):
        conv = self.conversation(self.t1, self.ig, "instagram", "ig-old", minutes_ago=25 * 60)
        detail = self.detail(conv)
        self.assertFalse(detail["reply_allowed"])
        self.assertIn("24 hours", detail["reply_blocked_reason"])
        with patch("routers.instagram.send_instagram_text") as send:
            res = self.reply(conv)
        self.assertEqual(res.status_code, 409)
        send.assert_not_called()
        human_mode, messages = self.stored(conv)
        self.assertFalse(human_mode)
        self.assertEqual(len(messages), 1)

    def test_a_disconnected_channel_cannot_be_replied_to(self):
        with SessionLocal() as db:
            db.query(WhatsAppConnection).filter_by(agent_id=self.wa).delete()
            db.commit()
        conv = self.conversation(self.t1, self.wa, "whatsapp", "919800000003")
        res = self.reply(conv)
        self.assertEqual(res.status_code, 409)
        self.assertIn("no longer connected", res.json()["detail"])

    def test_a_whatsapp_customer_who_opted_out_cannot_be_messaged(self):
        with SessionLocal() as db:
            db.add(WhatsAppOptOut(tenant_id=self.t1, visitor_number="919800000004"))
            db.commit()
        conv = self.conversation(self.t1, self.wa, "whatsapp", "919800000004")
        with patch("routers.whatsapp.send_whatsapp_text") as send:
            res = self.reply(conv)
        self.assertEqual(res.status_code, 409)
        self.assertIn("opted out", res.json()["detail"])
        send.assert_not_called()

    def test_a_failed_send_is_reported_and_nothing_is_saved(self):
        conv = self.conversation(self.t1, self.wa, "whatsapp", "919800000005")
        with patch("routers.whatsapp.send_whatsapp_text", side_effect=RuntimeError("Error validating access token: Session expired")):
            res = self.reply(conv)
        self.assertEqual(res.status_code, 502)
        self.assertIn("Nothing was sent", res.json()["detail"])
        human_mode, messages = self.stored(conv)
        self.assertFalse(human_mode)
        self.assertEqual(len(messages), 1)

    def test_empty_and_too_long_messages_are_rejected(self):
        conv = self.conversation(self.t1, self.ig, "instagram", "ig-len")
        with patch("routers.instagram.send_instagram_text") as send:
            self.assertEqual(self.reply(conv, "   ").status_code, 422)
            long = self.reply(conv, "x" * 1001)
        self.assertEqual(long.status_code, 422)
        self.assertIn("1000", long.json()["detail"])
        send.assert_not_called()

    # ── website: no outbound API, the widget picks the reply up ───────────
    def test_website_reply_reaches_the_widget_through_polling(self):
        visitor = f"v-{uuid.uuid4().hex}"
        conv = self.conversation(self.t1, self.web, "website", visitor)
        key = self.client.get("/api/auth/tenant", headers=self.h1).json()["widget_key"]

        def poll(**extra):
            params = {"agent_id": self.web, "widget_key": key, "visitor_id": visitor, **extra}
            return self.client.get("/api/chat/poll", params=params, headers={"Origin": "http://localhost"})

        self.assertEqual(poll().json(), {"messages": [], "human_mode": False})
        res = self.reply(conv, "Hello, a team member here!")
        self.assertEqual(res.status_code, 201)
        data = poll().json()
        self.assertTrue(data["human_mode"])
        self.assertEqual([m["text"] for m in data["messages"]], ["Hello, a team member here!"])
        # the widget remembers the newest timestamp and only asks for what is newer
        self.assertEqual(poll(since=data["messages"][-1]["created_at"]).json()["messages"], [])
        # a different visitor never sees it
        other = self.client.get("/api/chat/poll", params={"agent_id": self.web, "widget_key": key, "visitor_id": "someone-else"}, headers={"Origin": "http://localhost"})
        self.assertEqual(other.json()["messages"], [])

        # the visitor writes back: stored, but the AI does not answer
        with fake_llm(completion("AI answer")) as llm:
            chat = self.client.post(
                "/api/chat", json={"agent_id": self.web, "widget_key": key, "visitor_id": visitor, "message": "thanks, and the price?"},
                headers={"Origin": "http://localhost"},
            )
        self.assertEqual(chat.status_code, 200)
        self.assertEqual(chat.json()["reply"], "")
        llm.assert_not_called()

        # the history the widget redraws marks the human reply
        hist = self.client.get("/api/chat/history", params={"agent_id": self.web, "widget_key": key, "visitor_id": visitor}, headers={"Origin": "http://localhost"}).json()
        self.assertEqual([(m["sender"], m["human"]) for m in hist["messages"]], [("visitor", False), ("agent", True), ("visitor", False)])

    # ── isolation ─────────────────────────────────────────────────────────
    def test_another_business_cannot_reply_or_take_over(self):
        conv = self.conversation(self.t1, self.wa, "whatsapp", "919800000006")
        with patch("routers.whatsapp.send_whatsapp_text") as send:
            self.assertEqual(self.reply(conv, headers=self.h2).status_code, 404)
        send.assert_not_called()
        self.assertEqual(self.client.post(f"/api/conversations/{conv}/human-mode", json={"enabled": True}, headers=self.h2).status_code, 404)
        self.assertFalse(self.stored(conv)[0])

    def test_requires_login(self):
        conv = self.conversation(self.t1, self.web, "website", "v-x")
        self.assertEqual(self.client.post(f"/api/conversations/{conv}/reply", json={"text": "hi"}).status_code, 401)
        self.assertEqual(self.client.post(f"/api/conversations/{conv}/human-mode", json={"enabled": True}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
