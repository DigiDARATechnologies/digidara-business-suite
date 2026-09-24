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
from models import Agent, Conversation, KnowledgeChunk, Lead, Message, PasswordResetToken, Tenant, TokenUsage, User
from rate_limit import auth_limiter, chat_limiter


class BuildRetrievalQueryTests(unittest.TestCase):
    """Unit coverage for the pure query-enrichment function -- see '[Web
    Chatbot] Knowledge retrieval and follow-up context are inconsistent'.
    A short elliptical follow-up like "Are you open on Saturday?" doesn't
    share enough vocabulary with its own topic's knowledge chunk to clear
    the relevance threshold alone; folding in the prior exchange fixes that.
    """

    def test_first_turn_with_no_history_is_unchanged(self):
        self.assertEqual(chat_module._build_retrieval_query("Are you open on Saturday?", []), "Are you open on Saturday?")

    def test_follow_up_folds_in_the_prior_exchange(self):
        history = [
            {"role": "user", "content": "What are your business hours?"},
            {"role": "assistant", "content": "9 AM to 6 PM IST, Monday through Friday."},
        ]
        query = chat_module._build_retrieval_query("Are you open on Saturday?", history)
        self.assertIn("What are your business hours?", query)
        self.assertIn("9 AM to 6 PM IST, Monday through Friday.", query)
        self.assertIn("Are you open on Saturday?", query)

    def test_only_the_last_exchange_is_used_not_the_full_history(self):
        # A longer history shouldn't dilute the query with stale topics --
        # only the most recent exchange is folded in.
        history = [
            {"role": "user", "content": "What is your return policy?"},
            {"role": "assistant", "content": "30-day returns with a receipt."},
            {"role": "user", "content": "What are your business hours?"},
            {"role": "assistant", "content": "9 AM to 6 PM IST, Monday through Friday."},
        ]
        query = chat_module._build_retrieval_query("Are you open on Saturday?", history)
        self.assertNotIn("return policy", query)
        self.assertIn("business hours", query)


class ChatRetrievalUsesEnrichedQueryTests(unittest.TestCase):
    """Integration coverage confirming the endpoint actually wires the
    enriched query into retrieval (not just that the helper function works
    in isolation) -- these hit the real configured database (see
    test_session_revocation.py's docstring for why), so created rows are
    cleaned up in tearDown.
    """

    def setUp(self):
        auth_limiter._buckets.clear()
        chat_limiter._buckets.clear()
        self.client = TestClient(app)
        self.email = f"chat-followup-{uuid.uuid4().hex}@example.com"
        signup = self.client.post(
            "/api/auth/signup",
            json={"business_name": "Followup Co", "email": self.email, "password": "TestPassw0rd!"},
        )
        self.assertEqual(signup.status_code, 201)
        self.headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

        agent = self.client.post(
            "/api/agents", json={"name": "Test Agent", "channel": "website", "tone": "friendly"}, headers=self.headers
        )
        self.assertEqual(agent.status_code, 201)
        self.agent_id = agent.json()["id"]
        self.visitor_id = f"visitor-{uuid.uuid4().hex}"

    def tearDown(self):
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            if user is not None:
                tenant_id = user.tenant_id
                db.query(TokenUsage).filter(TokenUsage.tenant_id == tenant_id).delete()
                db.query(Message).filter(Message.tenant_id == tenant_id).delete()
                db.query(Lead).filter(Lead.tenant_id == tenant_id).delete()
                db.query(Conversation).filter(Conversation.tenant_id == tenant_id).delete()
                db.query(KnowledgeChunk).filter(KnowledgeChunk.tenant_id == tenant_id).delete()
                db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id).delete()
                db.query(Agent).filter(Agent.tenant_id == tenant_id).delete()
                db.delete(user)
                db.flush()
                db.query(Tenant).filter(Tenant.id == tenant_id).delete()
                db.commit()
        finally:
            db.close()

    def _fake_reply(self, text="ok"):
        return ChatReply(text=text, usage=ChatUsage(input_tokens=1, output_tokens=1))

    def _chat(self, message):
        return self.client.post(
            "/api/chat",
            json={"agent_id": self.agent_id, "visitor_id": self.visitor_id, "message": message},
            headers=self.headers,
        )

    def test_first_turn_retrieval_query_is_the_raw_message(self):
        with patch.object(chat_module, "_retrieve_knowledge", return_value=[]) as mock_retrieve, \
                patch.object(chat_module, "generate_reply", return_value=self._fake_reply()):
            resp = self._chat("What are your business hours?")
        self.assertEqual(resp.status_code, 200)
        mock_retrieve.assert_called_once()
        self.assertEqual(mock_retrieve.call_args.args[2], "What are your business hours?")

    def test_follow_up_retrieval_query_includes_the_prior_exchange(self):
        with patch.object(chat_module, "_retrieve_knowledge", return_value=[]), \
                patch.object(chat_module, "generate_reply", return_value=self._fake_reply("9 AM to 6 PM IST, Monday through Friday.")):
            first = self._chat("What are your business hours?")
        self.assertEqual(first.status_code, 200)

        with patch.object(chat_module, "_retrieve_knowledge", return_value=[]) as mock_retrieve, \
                patch.object(chat_module, "generate_reply", return_value=self._fake_reply()):
            second = self._chat("Are you open on Saturday?")
        self.assertEqual(second.status_code, 200)
        mock_retrieve.assert_called_once()
        enriched_query = mock_retrieve.call_args.args[2]
        self.assertIn("What are your business hours?", enriched_query)
        self.assertIn("9 AM to 6 PM IST, Monday through Friday.", enriched_query)
        self.assertIn("Are you open on Saturday?", enriched_query)


if __name__ == "__main__":
    unittest.main()
