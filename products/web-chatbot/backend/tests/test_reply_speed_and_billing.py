"""Reply delivery order (reply first, lead summary after), the typing indicator, and the BILLING_ENFORCED switch."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import update

import ai_engine
import channel_runtime
import lead_gate
from billing_service import billing_enforced, has_credit
from channel_runtime import ReplyJob, answer_job, arm_job
from fakes import completion, fake_llm
from models import Message, Tenant
from test_ai_engine import EngineBase


class DeferredSummaryTests(EngineBase):
    def setUp(self):
        super().setUp()
        self.agent.channel = "messenger"
        self.db.commit()
        self.conv = self.conversation(channel="messenger", visitor="m-1")
        self.db.add(Message(conversation_id=self.conv.id, tenant_id=self.tenant.id, sender="visitor", text="hello"))
        self.db.commit()
        self._original_sender = channel_runtime._SENDERS.get("messenger")
        self.addCleanup(self._restore_sender)

    def _restore_sender(self):
        if self._original_sender is None:
            channel_runtime._SENDERS.pop("messenger", None)
        else:
            channel_runtime._SENDERS["messenger"] = self._original_sender

    def test_the_reply_is_sent_before_the_summary_is_written(self):
        order = []
        job = arm_job(ReplyJob(
            channel="messenger", conversation_id=self.conv.id, tenant_id=self.tenant.id,
            agent_id=self.agent.id, visitor_id="m-1", connection_id="c1",
        ))
        channel_runtime._SENDERS["messenger"] = lambda db, j, text: order.append(("sent", text))
        with patch.object(ai_engine, "refresh_lead_summary", side_effect=lambda *a, **k: order.append(("summary",))), \
                fake_llm(completion("Hi there")):
            sent = answer_job(job, self.db)
        self.assertEqual(sent, "Hi there")
        self.assertEqual(order, [("sent", "Hi there"), ("summary",)])

    def test_without_deferral_the_summary_still_runs_inline(self):
        with patch.object(ai_engine, "refresh_lead_summary") as summary, fake_llm(completion("ok")):
            reply = ai_engine.generate_agent_reply(self.db, self.agent, self.conv, "hello", "messenger", user_message_saved=True)
        summary.assert_called_once()
        self.assertIsNone(reply.after_send)

    def test_a_failing_summary_never_breaks_the_delivered_reply(self):
        job = arm_job(ReplyJob(
            channel="messenger", conversation_id=self.conv.id, tenant_id=self.tenant.id,
            agent_id=self.agent.id, visitor_id="m-1", connection_id="c1",
        ))
        channel_runtime._SENDERS["messenger"] = lambda db, j, text: None
        with patch.object(ai_engine, "refresh_lead_summary", side_effect=RuntimeError("boom")), fake_llm(completion("Hi")):
            self.assertEqual(answer_job(job, self.db), "Hi")


class BillingSwitchTests(EngineBase):
    def set_balance(self, value):
        """Pack replies = value, with the trial over (so no plan replies left)."""
        from datetime import datetime, timedelta
        self.db.execute(update(Tenant).where(Tenant.id == self.tenant.id).values(
            token_balance=value, trial_ends_at=datetime.utcnow() - timedelta(days=1)))
        self.db.commit()

    def test_enforced_by_default_at_zero_balance(self):
        self.set_balance(0)
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BILLING_ENFORCED", None)
            self.assertTrue(billing_enforced())
            self.assertFalse(has_credit(self.db, self.tenant.id))

    def test_switched_off_keeps_agents_replying_at_zero(self):
        self.set_balance(0)
        for value in ("0", "false", "OFF", "no"):
            with patch.dict(os.environ, {"BILLING_ENFORCED": value}):
                self.assertFalse(billing_enforced())
                self.assertTrue(has_credit(self.db, self.tenant.id))

    def test_a_reply_goes_out_at_zero_balance_when_not_enforced(self):
        self.set_balance(0)
        conv = self.conversation()
        with patch.dict(os.environ, {"BILLING_ENFORCED": "0"}), fake_llm(completion("Still here")):
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "hi", "website")
        self.assertEqual(reply.text, "Still here")


class TypingIndicatorTests(unittest.TestCase):
    def test_typing_is_sent_for_registered_channels_and_failures_are_ignored(self):
        calls = []
        done = []

        def typing_sender(db, job):
            calls.append(job.visitor_id)
            raise RuntimeError("Meta is down")  # must be swallowed

        job = ReplyJob(channel="typing-test", conversation_id="c", tenant_id="t", agent_id="a", visitor_id="v-9", connection_id="x")
        channel_runtime.register_channel("typing-test", lambda *a: None, None, typing_sender)
        try:
            channel_runtime._show_typing(job)
            for _ in range(100):
                if calls:
                    break
                import time
                time.sleep(0.02)
            self.assertEqual(calls, ["v-9"])
        finally:
            channel_runtime._TYPING_SENDERS.pop("typing-test", None)
            channel_runtime._SENDERS.pop("typing-test", None)

    def test_channels_without_a_typing_sender_are_skipped(self):
        job = ReplyJob(channel="whatsapp", conversation_id="c", tenant_id="t", agent_id="a", visitor_id="v", connection_id="x")
        channel_runtime._show_typing(job)  # must not raise


class AskTextWordingTests(EngineBase):
    def test_questions_are_capitalised_after_a_greeting_and_names_get_a_capital(self):
        phone = {"key": "phone", "label": "Phone", "type": "phone", "mode": "required"}
        name = {"key": "name", "label": "Name", "type": "text", "mode": "required"}
        lead = type("L", (), {"name": None})()
        self.assertTrue(lead_gate.ask_text(self.agent, name, lead).startswith("Hi! Before we start, could you share your name?"))
        lead.name = "sanjay kumar"
        self.assertTrue(lead_gate.ask_text(self.agent, phone, lead).startswith("Thanks Sanjay Kumar! Could you share your phone?"))


if __name__ == "__main__":
    unittest.main()
