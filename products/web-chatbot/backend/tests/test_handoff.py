import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


from crypto_utils import encrypt_token
from database import Base
from handoff import requests_handoff
from models import Agent, Lead, MessengerConnection, Tenant
from routers.messenger import _process_webhook_payload


class HandoffMatchingTests(unittest.TestCase):
    """See '[Social / Handoff] Messenger and Instagram human-handoff matching
    is too exact' -- the old matcher only fired on an exact full-message
    equal to a fixed short phrase, so "Can I speak to a human?" never
    matched."""

    def test_matches_natural_request_phrases(self):
        for text in [
            "Can I speak to a human?",
            "can you connect me to an agent",
            "I'd like to talk to a person please.",
            "Is there a real person I can talk to?",
            "I need a human, this isn't working",
        ]:
            self.assertTrue(requests_handoff(text), f"expected a match for: {text!r}")

    def test_matches_bare_keywords_as_the_whole_message(self):
        for text in ["agent", "Human", "  representative  ", "support."]:
            self.assertTrue(requests_handoff(text), f"expected a match for: {text!r}")

    def test_does_not_match_unrelated_messages_containing_the_bare_words(self):
        for text in [
            "I bought this from a travel agent last year",
            "My human resources question is about payroll",
            "What kind of support do you offer for this product?",
            "hi",
            "What are your business hours?",
        ]:
            self.assertFalse(requests_handoff(text), f"unexpected match for: {text!r}")


class MessengerHandoffEndToEndTest(unittest.TestCase):
    """Proves the exact phrase from the bug report now triggers handoff
    through the real webhook path, not just the matcher in isolation."""

    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)

    def test_natural_handoff_request_reaches_a_human_on_messenger(self):
        with Session(self.engine) as db:
            tenant = Tenant(name="Tenant A")
            db.add(tenant)
            db.flush()
            agent = Agent(tenant_id=tenant.id, name="Agent A", channel="messenger", tone="helpful")
            db.add(agent)
            db.flush()
            db.add(MessengerConnection(
                tenant_id=tenant.id, agent_id=agent.id, page_id="page-a",
                page_access_token=encrypt_token("token-a"), page_name="Page A",
            ))
            db.commit()

            with patch("routers.messenger.send_messenger_text") as send, \
                    patch("routers.messenger.generate_reply") as generate_reply:
                _process_webhook_payload(
                    {"entry": [{"id": "page-a", "messaging": [
                        {"sender": {"id": "visitor-a"}, "message": {"text": "Can I speak to a human?"}}
                    ]}]},
                    db,
                )

            # Handed off directly -- never routed to the AI at all.
            generate_reply.assert_not_called()
            send.assert_called_once()
            lead = db.scalar(select(Lead).where(Lead.tenant_id == tenant.id))
            self.assertEqual(lead.stage, "Contacted")


if __name__ == "__main__":
    unittest.main()
