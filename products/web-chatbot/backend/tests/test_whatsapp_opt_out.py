"""WhatsApp Business policy requires honoring an opt-out (STOP-style
keyword) until the visitor explicitly opts back in (START-style keyword) --
these tests prove that boundary, independent of tenant-isolation tests."""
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


from channel_runtime import answer_jobs_now
from fakes import completion
from crypto_utils import encrypt_token
from message_timestamps import ordered_message_timestamps
from database import Base
from models import Agent, Conversation, Message, Tenant, WhatsAppConnection, WhatsAppOptOut
from routers.whatsapp import _handle_inbound_message as _record_inbound

_FAKE_REPLY = completion("agent reply", tokens=(1, 1))


def _handle_inbound_message(db, phone_number_id, message):
    """Record the inbound message, then answer it right away (no debounce)."""
    job = _record_inbound(db, phone_number_id, message)
    if job is not None:
        answer_jobs_now([job], db)


class WhatsAppOptOutTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        ordered_message_timestamps(self.db)
        self.tenant = Tenant(name="Acme Co")
        self.db.add(self.tenant)
        self.db.flush()
        self.agent = Agent(tenant_id=self.tenant.id, name="Support Bot", channel="whatsapp", tone="friendly")
        self.db.add(self.agent)
        self.db.flush()
        self.connection = WhatsAppConnection(
            tenant_id=self.tenant.id, agent_id=self.agent.id, phone_number_id="phone-a", waba_id="waba-a",
            access_token=encrypt_token("token-a"), display_phone_number="+1-a",
        )
        self.db.add(self.connection)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def _message(self, phone_number_id: str, visitor: str, text: str) -> dict:
        return {"from": visitor, "type": "text", "text": {"body": text}}

    def test_stop_keyword_records_opt_out_and_sends_no_ai_reply(self):
        with patch("routers.whatsapp.send_whatsapp_text") as send, \
                patch("ai_engine.llm_complete", return_value=_FAKE_REPLY) as generate:
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "STOP"))

        generate.assert_not_called()
        send.assert_called_once()
        self.assertIn("unsubscribed", send.call_args.kwargs["text"].lower())
        opt_out = self.db.scalar(
            select(WhatsAppOptOut).where(
                WhatsAppOptOut.tenant_id == self.tenant.id, WhatsAppOptOut.visitor_number == "visitor-1"
            )
        )
        self.assertIsNotNone(opt_out)

    def test_opt_out_is_case_insensitive_and_whitespace_tolerant(self):
        with patch("routers.whatsapp.send_whatsapp_text"), patch("ai_engine.llm_complete", return_value=_FAKE_REPLY) as generate:
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "  Unsubscribe  "))
        generate.assert_not_called()
        self.assertTrue(
            self.db.scalar(
                select(WhatsAppOptOut).where(
                    WhatsAppOptOut.tenant_id == self.tenant.id, WhatsAppOptOut.visitor_number == "visitor-1"
                )
            )
            is not None
        )

    def test_message_containing_stop_as_a_word_does_not_trigger_opt_out(self):
        """Only an exact keyword message opts out -- not any message that
        happens to contain the word (e.g. 'please stop calling me')."""
        with patch("routers.whatsapp.send_whatsapp_text"), \
                patch("ai_engine.llm_complete", return_value=_FAKE_REPLY) as generate:
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "please stop calling me"))
        generate.assert_called_once()
        self.assertIsNone(
            self.db.scalar(
                select(WhatsAppOptOut).where(
                    WhatsAppOptOut.tenant_id == self.tenant.id, WhatsAppOptOut.visitor_number == "visitor-1"
                )
            )
        )

    def test_cancel_is_a_normal_message_answered_by_the_ai_not_an_opt_out(self):
        """'cancel' / 'cancel my booking' / 'end' / 'quit' are things customers say; only
        stop / unsubscribe / stopall opt out."""
        for text in ("cancel", "Cancel my booking", "end", "quit"):
            with patch("routers.whatsapp.send_whatsapp_text") as send, \
                    patch("ai_engine.llm_complete", return_value=_FAKE_REPLY) as generate:
                _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", text))
            generate.assert_called_once()
            send.assert_called_once()
            self.assertEqual("agent reply", send.call_args.kwargs["text"])
        self.assertIsNone(
            self.db.scalar(select(WhatsAppOptOut).where(WhatsAppOptOut.tenant_id == self.tenant.id))
        )

    def test_stopall_opts_out(self):
        with patch("routers.whatsapp.send_whatsapp_text"), patch("ai_engine.llm_complete") as generate:
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "STOPALL"))
        generate.assert_not_called()
        self.assertIsNotNone(self.db.scalar(select(WhatsAppOptOut).where(WhatsAppOptOut.tenant_id == self.tenant.id)))

    def test_opted_out_visitor_receives_no_further_messages(self):
        self.db.add(WhatsAppOptOut(tenant_id=self.tenant.id, visitor_number="visitor-1"))
        self.db.commit()

        with patch("routers.whatsapp.send_whatsapp_text") as send, \
                patch("ai_engine.llm_complete", return_value=_FAKE_REPLY) as generate:
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "hello again"))

        generate.assert_not_called()
        send.assert_not_called()
        # The inbound message is still recorded for the business's own records.
        conversation = self.db.scalar(select(Conversation).where(Conversation.visitor_id == "visitor-1"))
        messages = list(self.db.scalars(select(Message).where(Message.conversation_id == conversation.id)))
        self.assertEqual(1, len(messages))
        self.assertEqual("hello again", messages[0].text)

    def test_start_keyword_clears_opt_out_and_sends_confirmation_not_ai_reply(self):
        self.db.add(WhatsAppOptOut(tenant_id=self.tenant.id, visitor_number="visitor-1"))
        self.db.commit()

        with patch("routers.whatsapp.send_whatsapp_text") as send, \
                patch("ai_engine.llm_complete", return_value=_FAKE_REPLY) as generate:
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "START"))

        generate.assert_not_called()
        send.assert_called_once()
        self.assertIn("resubscribed", send.call_args.kwargs["text"].lower())
        self.assertIsNone(
            self.db.scalar(
                select(WhatsAppOptOut).where(
                    WhatsAppOptOut.tenant_id == self.tenant.id, WhatsAppOptOut.visitor_number == "visitor-1"
                )
            )
        )

    def test_normal_message_after_opting_back_in_gets_an_ai_reply_again(self):
        with patch("routers.whatsapp.send_whatsapp_text"), patch("ai_engine.llm_complete", return_value=_FAKE_REPLY):
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "STOP"))
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "START"))

        with patch("routers.whatsapp.send_whatsapp_text") as send, \
                patch("ai_engine.llm_complete", return_value=_FAKE_REPLY) as generate:
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "hi there"))

        generate.assert_called_once()
        send.assert_called_once()

    def test_opt_out_is_scoped_per_tenant(self):
        """Opting out of tenant A's WhatsApp number must not affect the same
        visitor phone number messaging a different tenant's number."""
        other_tenant = Tenant(name="Other Co")
        self.db.add(other_tenant)
        self.db.flush()
        other_agent = Agent(tenant_id=other_tenant.id, name="Other Bot", channel="whatsapp", tone="friendly")
        self.db.add(other_agent)
        self.db.flush()
        other_connection = WhatsAppConnection(
            tenant_id=other_tenant.id, agent_id=other_agent.id, phone_number_id="phone-b", waba_id="waba-b",
            access_token=encrypt_token("token-b"), display_phone_number="+1-b",
        )
        self.db.add(other_connection)
        self.db.commit()

        with patch("routers.whatsapp.send_whatsapp_text"), patch("ai_engine.llm_complete", return_value=_FAKE_REPLY):
            _handle_inbound_message(self.db, "phone-a", self._message("phone-a", "visitor-1", "STOP"))

        with patch("routers.whatsapp.send_whatsapp_text") as send, \
                patch("ai_engine.llm_complete", return_value=_FAKE_REPLY) as generate:
            _handle_inbound_message(self.db, "phone-b", self._message("phone-b", "visitor-1", "hello"))

        generate.assert_called_once()
        send.assert_called_once()


if __name__ == "__main__":
    unittest.main()
