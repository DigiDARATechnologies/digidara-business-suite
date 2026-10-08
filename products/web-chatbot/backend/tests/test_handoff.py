"""Human handoff is decided by the LLM through the request_human_agent tool --
there is no keyword/phrase matching any more."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


import handoff
from ai_engine import generate_agent_reply, get_or_create_conversation
from crypto_utils import encrypt_token
from database import Base
from fakes import LEAD_FIELDS, completion, fake_llm
from models import Agent, Conversation, Lead, MessengerConnection, Tenant, User
from routers.messenger import _process_and_reply

HANDOFF_CALL = ("request_human_agent", {"reason": "visitor wants to talk to a person"})


class HandoffModuleTests(unittest.TestCase):
    def test_keyword_matching_is_gone(self):
        self.assertFalse(hasattr(handoff, "requests_handoff"))
        self.assertFalse(hasattr(handoff, "EXACT_PHRASES"))
        self.assertFalse(hasattr(handoff, "REQUEST_PHRASES"))
        self.assertTrue(callable(handoff.notify_handoff))


class HandoffToolTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant = Tenant(name="Tenant A")
        self.db.add(self.tenant)
        self.db.flush()
        self.db.add(User(tenant_id=self.tenant.id, email="owner@example.com", password_hash="x", role="owner"))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def _agent(self, channel):
        agent = Agent(tenant_id=self.tenant.id, name=f"{channel} bot", channel=channel, tone="helpful", lead_capture_fields=LEAD_FIELDS)
        self.db.add(agent)
        self.db.commit()
        return agent

    def test_website_flags_the_conversation_but_the_ai_keeps_answering(self):
        agent = self._agent("website")
        conversation = get_or_create_conversation(self.db, self.tenant.id, agent, "v1", "website")
        with fake_llm(completion("", tool_calls=[HANDOFF_CALL]), completion("Our team will help you personally.")), \
                patch("handoff.send_email") as email:
            reply = generate_agent_reply(self.db, agent, conversation, "I want a person", "website")
        self.assertEqual("Our team will help you personally.", reply.text)
        self.assertEqual(["request_human_agent"], reply.tool_names)
        self.db.refresh(conversation)
        self.assertIsNotNone(conversation.handoff_requested_at)
        self.assertEqual("visitor wants to talk to a person", conversation.handoff_reason)
        lead = self.db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
        self.assertEqual("New", lead.stage)  # website: flag only, not paused
        email.assert_called_once()
        self.assertEqual("owner@example.com", email.call_args.kwargs["to"])

        # Next message is answered normally.
        with fake_llm(completion("Happy to keep helping.")):
            again = generate_agent_reply(self.db, agent, conversation, "and the price?", "website")
        self.assertEqual("Happy to keep helping.", again.text)

    def test_owner_is_emailed_only_once_per_conversation(self):
        agent = self._agent("whatsapp")
        conversation = get_or_create_conversation(self.db, self.tenant.id, agent, "9198", "whatsapp")
        with patch("handoff.send_email") as email:
            for _ in range(2):
                with fake_llm(completion("", tool_calls=[HANDOFF_CALL]), completion("Noted.")):
                    generate_agent_reply(self.db, agent, conversation, "call me", "whatsapp")
        email.assert_called_once()

    def test_dashboard_test_chat_only_simulates_the_tool(self):
        agent = self._agent("website")
        conversation = get_or_create_conversation(self.db, self.tenant.id, agent, "dash", "test")
        with fake_llm(completion("", tool_calls=[HANDOFF_CALL]), completion("The team will help.")), \
                patch("handoff.send_email") as email:
            reply = generate_agent_reply(self.db, agent, conversation, "human please", "whatsapp", dry_run=True)
        self.assertTrue(reply.tool_calls[0]["result"]["simulated"])
        email.assert_not_called()
        self.db.refresh(conversation)
        self.assertIsNone(conversation.handoff_requested_at)
        self.assertIsNone(self.db.scalar(select(Lead).where(Lead.conversation_id == conversation.id)))


class MessengerHandoffEndToEndTest(unittest.TestCase):
    """On Messenger/Instagram a handoff pauses the AI until the owner takes over."""

    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)

    def _payload(self, text):
        return {"entry": [{"id": "page-a", "messaging": [{"sender": {"id": "visitor-a"}, "message": {"mid": f"m-{text}", "text": text}}]}]}

    def test_ai_requested_handoff_pauses_the_conversation(self):
        with Session(self.engine) as db:
            tenant = Tenant(name="Tenant A")
            db.add(tenant)
            db.flush()
            db.add(User(tenant_id=tenant.id, email="owner@example.com", password_hash="x", role="owner"))
            agent = Agent(tenant_id=tenant.id, name="Agent A", channel="messenger", tone="helpful", lead_capture_fields=LEAD_FIELDS)
            db.add(agent)
            db.flush()
            db.add(MessengerConnection(
                tenant_id=tenant.id, agent_id=agent.id, page_id="page-a",
                page_access_token=encrypt_token("token-a"), page_name="Page A",
            ))
            db.commit()

            with patch("routers.messenger.send_messenger_text") as send, patch("handoff.send_email") as email, \
                    fake_llm(completion("", tool_calls=[HANDOFF_CALL]), completion("I'll get the team to reach out.")):
                _process_and_reply(self._payload("Can I speak to a human?"), db)

            send.assert_called_once()
            self.assertEqual("I'll get the team to reach out.", send.call_args.kwargs["text"])
            email.assert_called_once()
            lead = db.scalar(select(Lead).where(Lead.tenant_id == tenant.id))
            self.assertEqual("Contacted", lead.stage)

            # Paused: the next message is stored but gets no AI reply.
            with patch("routers.messenger.send_messenger_text") as send2, fake_llm(completion("should not be used")) as llm:
                _process_and_reply(self._payload("hello?"), db)
            llm.assert_not_called()
            send2.assert_not_called()

    def test_a_handoff_phrase_alone_does_not_trigger_anything(self):
        """No keyword rules: 'speak to a human' just goes to the model, which decides."""
        with Session(self.engine) as db:
            tenant = Tenant(name="Tenant A")
            db.add(tenant)
            db.flush()
            agent = Agent(tenant_id=tenant.id, name="Agent A", channel="messenger", tone="helpful", lead_capture_fields=LEAD_FIELDS)
            db.add(agent)
            db.flush()
            db.add(MessengerConnection(
                tenant_id=tenant.id, agent_id=agent.id, page_id="page-a",
                page_access_token=encrypt_token("token-a"), page_name="Page A",
            ))
            db.commit()
            with patch("routers.messenger.send_messenger_text") as send, patch("handoff.send_email") as email, \
                    fake_llm(completion("Sure - what do you need help with?")):
                _process_and_reply(self._payload("speak to a human"), db)
            self.assertEqual("Sure - what do you need help with?", send.call_args.kwargs["text"])
            email.assert_not_called()
            self.assertEqual("New", db.scalar(select(Lead).where(Lead.tenant_id == tenant.id)).stage)


if __name__ == "__main__":
    unittest.main()
