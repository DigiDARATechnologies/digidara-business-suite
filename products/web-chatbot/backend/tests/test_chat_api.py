"""HTTP layer of the website chat: Test-chat channel simulation, SSE streaming, one engine for all."""
import json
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

from ai_client import ChatUsage, Completion
from billing_plans import TRIAL_TOKENS
from database import SessionLocal
from fakes import completion, fake_llm
from main import app
from fakes import LEAD_FIELDS
from models import Conversation, Lead, Message, Tenant
from rate_limit import auth_limiter, chat_limiter

ORIGIN = {"Origin": "http://localhost:3000"}


class ChatApiBase(unittest.TestCase):
    def setUp(self):
        auth_limiter._buckets.clear()
        chat_limiter._buckets.clear()
        self.client = TestClient(app)
        email = f"chatapi-{uuid.uuid4().hex}@example.com"
        auth = self.client.post("/api/auth/signup", json={"business_name": "Chat Co", "email": email, "password": "Passw0rd!x"}).json()
        self.headers = {"Authorization": f"Bearer {auth['access_token']}"}
        self.tenant_id = auth["tenant_id"]
        self.widget_key = self.client.get("/api/auth/tenant", headers=self.headers).json()["widget_key"]
        agent = self.client.post("/api/agents", json={"name": "Bot", "channel": "website", "tone": "Friendly", "lead_capture_fields": LEAD_FIELDS}, headers=self.headers).json()
        self.agent_id = agent["id"]

    def balance(self):
        """AI replies left (plan replies left this month + pack replies)."""
        import billing_service
        db = SessionLocal()
        try:
            return billing_service.replies_left(db, self.tenant_id)
        finally:
            db.close()

    def public(self, message="hello", visitor="v-1", **extra):
        return {"agent_id": self.agent_id, "widget_key": self.widget_key, "visitor_id": visitor, "message": message, **extra}

    def dashboard(self, message="hello", visitor="dash", **extra):
        return {"agent_id": self.agent_id, "visitor_id": visitor, "message": message, **extra}


class TestChatSimulationTests(ChatApiBase):
    def test_dashboard_test_chat_can_simulate_each_channel(self):
        expected = {"website": "markdown is rendered", "whatsapp": "*single asterisks*", "instagram": "NO styling support", "messenger": "NO styling support"}
        for channel, marker in expected.items():
            with fake_llm(completion(f"reply on {channel}")) as llm:
                res = self.client.post("/api/chat", json=self.dashboard(visitor=f"dash-{channel}", simulate_channel=channel), headers=self.headers)
            self.assertEqual(200, res.status_code, res.text)
            self.assertIn(marker, llm.call_args.args[0][0]["content"])
            self.assertEqual(f"reply on {channel}", res.json()["reply"])
            self.assertIn("knowledge_mode", res.json())

    def test_test_chat_simulates_tools_without_touching_real_data(self):
        call = ("save_lead", {"name": "Arjun", "phone": "9876511111", "intent_score": "Hot"})
        handoff = ("request_human_agent", {"reason": "wants to book"})
        with fake_llm(completion("", tool_calls=[call, handoff]), completion("The team will call you.")), patch("handoff.send_email") as email:
            res = self.client.post("/api/chat", json=self.dashboard("book now", simulate_channel="whatsapp"), headers=self.headers)
        body = res.json()
        self.assertEqual(["save_lead", "request_human_agent"], [t["name"] for t in body["tool_calls"]])
        self.assertTrue(all(t["result"].get("simulated") for t in body["tool_calls"]))
        email.assert_not_called()
        db = SessionLocal()
        try:
            self.assertEqual([], list(db.scalars(select(Lead).where(Lead.tenant_id == self.tenant_id))))
            conv = db.scalar(select(Conversation).where(Conversation.tenant_id == self.tenant_id))
            self.assertEqual("test", conv.channel)
            self.assertIsNone(conv.handoff_requested_at)
        finally:
            db.close()

    def test_test_chat_still_uses_tokens(self):
        before = self.balance()
        with fake_llm(completion("hi", tokens=(300, 50))):
            self.client.post("/api/chat", json=self.dashboard(), headers=self.headers)
        self.assertEqual(1, before - self.balance())  # the owner test chat uses one reply

    def test_public_visitors_cannot_pick_their_channel_or_see_debug_info(self):
        with fake_llm(completion("hello!")) as llm:
            res = self.client.post("/api/chat", json=self.public(simulate_channel="whatsapp"), headers=ORIGIN)
        self.assertEqual(200, res.status_code, res.text)
        self.assertIn("markdown is rendered", llm.call_args.args[0][0]["content"])  # the agent's own channel
        self.assertIsNone(res.json()["tool_calls"])
        self.assertIsNone(res.json()["knowledge_mode"])

    def test_real_visitor_chat_makes_one_model_call_and_creates_the_lead_row(self):
        with fake_llm(completion("hello!")) as llm:
            self.client.post("/api/chat", json=self.public(), headers=ORIGIN)
        self.assertEqual(1, llm.call_count)  # no extra per-message lead-scoring call any more
        db = SessionLocal()
        try:
            lead = db.scalar(select(Lead).where(Lead.tenant_id == self.tenant_id))
            self.assertEqual(("website", "New"), (lead.channel, lead.stage))
        finally:
            db.close()

    def test_unknown_simulated_channel_is_rejected(self):
        res = self.client.post("/api/chat", json=self.dashboard(simulate_channel="telegram"), headers=self.headers)
        self.assertEqual(422, res.status_code)


def parse_sse(text: str) -> list[dict]:
    return [json.loads(chunk[len("data: "):]) for chunk in text.split("\n\n") if chunk.startswith("data: ")]


def stream_of(*pieces, tokens=(40, 10), tool_calls=None):
    def fake(messages, tools):
        for piece in pieces:
            yield "delta", piece
        yield "done", Completion(text="".join(pieces), usage=ChatUsage(*tokens))
    return fake


class StreamEndpointTests(ChatApiBase):
    def test_sse_stream_sends_deltas_then_done_and_persists_everything(self):
        before = self.balance()
        with patch("ai_engine.llm_stream", side_effect=stream_of("Hel", "lo ", "there")):
            res = self.client.post("/api/chat/stream", json=self.public("hi"), headers=ORIGIN)
        self.assertEqual(200, res.status_code)
        self.assertTrue(res.headers["content-type"].startswith("text/event-stream"))
        self.assertEqual("no-cache", res.headers["cache-control"])
        events = parse_sse(res.text)
        self.assertEqual(["delta", "delta", "delta", "done"], [e["type"] for e in events])
        self.assertEqual("Hello there", events[-1]["reply"])
        self.assertTrue(events[-1]["conversation_id"])
        self.assertEqual(1, before - self.balance())  # the streamed reply uses one reply
        db = SessionLocal()
        try:
            texts = [(m.sender, m.text) for m in db.scalars(select(Message).where(Message.tenant_id == self.tenant_id).order_by(Message.created_at))]
            self.assertEqual([("visitor", "hi"), ("agent", "Hello there")], texts)
        finally:
            db.close()

    def test_stream_is_cors_readable_from_customer_sites_and_origin_checked(self):
        with patch("ai_engine.llm_stream", side_effect=stream_of("ok")):
            ok = self.client.post("/api/chat/stream", json=self.public(), headers=ORIGIN)
            blocked = self.client.post("/api/chat/stream", json=self.public(visitor="v-2"), headers={"Origin": "https://evil.example"})
        self.assertEqual("http://localhost:3000", ok.headers["access-control-allow-origin"])
        self.assertEqual(403, blocked.status_code)

    def test_stream_rejects_a_bad_widget_key(self):
        bad = self.public()
        bad["widget_key"] = "nope"
        self.assertEqual(404, self.client.post("/api/chat/stream", json=bad, headers=ORIGIN).status_code)

    def test_provider_errors_arrive_as_an_error_event(self):
        def boom(messages, tools):
            raise RuntimeError("provider down")
            yield  # pragma: no cover
        with patch("ai_engine.llm_stream", side_effect=boom):
            res = self.client.post("/api/chat/stream", json=self.public(), headers=ORIGIN)
        events = parse_sse(res.text)
        self.assertEqual("error", events[-1]["type"])
        self.assertEqual("The assistant is misconfigured.", events[-1]["detail"])

    def test_out_of_credit_visitor_gets_a_neutral_done_event_and_owner_an_error(self):
        db = SessionLocal()
        try:
            from datetime import datetime, timedelta
            tenant = db.get(Tenant, self.tenant_id)
            tenant.token_balance = 0
            tenant.trial_ends_at = datetime.utcnow() - timedelta(days=1)
            db.commit()
        finally:
            db.close()
        with patch("ai_engine.llm_stream") as stream:
            visitor = parse_sse(self.client.post("/api/chat/stream", json=self.public(), headers=ORIGIN).text)
            owner = parse_sse(self.client.post("/api/chat/stream", json=self.dashboard(), headers=self.headers).text)
        stream.assert_not_called()
        self.assertEqual("done", visitor[-1]["type"])
        self.assertIn("temporarily unavailable", visitor[-1]["reply"])
        self.assertEqual("error", owner[-1]["type"])

    def test_dashboard_stream_reports_simulated_tool_calls(self):
        calls = {"n": 0}

        def two_rounds(messages, tools):
            calls["n"] += 1
            if calls["n"] == 1:
                yield "done", completion("", tool_calls=[("request_human_agent", {"reason": "r"})], tokens=(5, 5))
            else:
                yield "delta", "The team will help."
                yield "done", completion("The team will help.", tokens=(5, 5))
        with patch("ai_engine.llm_stream", side_effect=two_rounds):
            events = parse_sse(self.client.post("/api/chat/stream", json=self.dashboard(simulate_channel="instagram"), headers=self.headers).text)
        done = events[-1]
        self.assertEqual("The team will help.", done["reply"])
        self.assertEqual("request_human_agent", done["tool_calls"][0]["name"])


if __name__ == "__main__":
    unittest.main()
