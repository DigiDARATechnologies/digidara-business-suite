import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

import ai_engine
import lead_summary
from ai_client import ChatUsage
from fakes import completion, fake_llm
from models import Lead, Message, TokenUsage
from test_ai_engine import SAVE_LEAD, EngineBase


class LeadSummaryTests(EngineBase):
    def chat(self, conv, text, *responses):
        with fake_llm(*responses):
            return ai_engine.generate_agent_reply(self.db, self.agent, conv, text, "website")

    def lead(self, conv):
        return self.db.scalar(select(Lead).where(Lead.conversation_id == conv.id))

    def test_summary_written_once_contact_captured_and_billed(self):
        conv = self.conversation()
        summarize = MagicMock(return_value=("The visitor wants a Maldives trip for 2 adults.", ChatUsage(120, 40)))
        before = self.balance()
        with patch("ai_engine.llm_summarize", summarize):
            with fake_llm(completion("", tool_calls=[SAVE_LEAD]), completion("Great, saved!")), patch("ai_engine.llm_summarize", summarize):
                ai_engine.generate_agent_reply(self.db, self.agent, conv, "Maldives for 2, call me", "website")
        lead = self.lead(conv)
        self.assertEqual(lead.conversation_summary, "The visitor wants a Maldives trip for 2 adults.")
        self.assertGreater(lead.summary_message_count, 0)
        summarize.assert_called_once()
        self.assertIn("Maldives for 2", summarize.call_args.args[0])
        # the summary call is logged, but it is background work, not a customer reply
        summary_rows = [u for u in self.db.scalars(select(TokenUsage)) if u.input_tokens == 120]
        self.assertEqual(1, len(summary_rows))
        self.assertFalse(summary_rows[0].is_reply)
        self.assertEqual(self.balance(), before)  # trial plan tokens are used before pack tokens

    def test_no_summary_before_any_contact_or_score(self):
        conv = self.conversation()
        summarize = MagicMock(return_value=("x", ChatUsage(1, 1)))
        with patch("ai_engine.llm_summarize", summarize):
            with fake_llm(completion("Hello!")), patch("ai_engine.llm_summarize", summarize):
                ai_engine.generate_agent_reply(self.db, self.agent, conv, "hi", "website")
        summarize.assert_not_called()
        self.assertIsNone(self.lead(conv).conversation_summary)

    def test_summary_only_refreshes_after_enough_new_messages(self):
        conv = self.conversation()
        lead = lead_summary and ai_engine.get_or_create_lead(self.db, self.tenant.id, conv, "website")
        lead.name = "Arjun"
        for i in range(3):
            self.db.add(Message(conversation_id=conv.id, tenant_id=self.tenant.id, sender="visitor", text=f"m{i}"))
        self.db.commit()
        summarize = MagicMock(return_value=("first", ChatUsage(10, 5)))
        agent = self.agent
        self.assertTrue(lead_summary.refresh_lead_summary(self.db, agent, conv, lead, summarize))
        self.assertFalse(lead_summary.refresh_lead_summary(self.db, agent, conv, lead, summarize))  # nothing new
        for i in range(lead_summary.REFRESH_EVERY_MESSAGES):
            self.db.add(Message(conversation_id=conv.id, tenant_id=self.tenant.id, sender="visitor", text=f"n{i}"))
        self.db.commit()
        summarize.return_value = ("second", ChatUsage(10, 5))
        self.assertTrue(lead_summary.refresh_lead_summary(self.db, agent, conv, lead, summarize))
        self.assertEqual(lead.conversation_summary, "second")
        self.assertEqual(summarize.call_args.args[1], "first")  # previous summary is passed back in

    def test_provider_failure_does_not_break_the_reply(self):
        conv = self.conversation()
        with patch("ai_engine.llm_summarize", side_effect=RuntimeError("down")):
            with fake_llm(completion("", tool_calls=[SAVE_LEAD]), completion("Saved!")), patch("ai_engine.llm_summarize", side_effect=RuntimeError("down")):
                reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "Maldives please", "website")
        self.assertEqual(reply.text, "Saved!")
        self.assertIsNone(self.lead(conv).conversation_summary)

    def test_dry_run_never_writes_a_summary(self):
        conv = self.conversation(channel="test")
        summarize = MagicMock(return_value=("x", ChatUsage(1, 1)))
        with fake_llm(completion("", tool_calls=[SAVE_LEAD]), completion("ok")), patch("ai_engine.llm_summarize", summarize):
            ai_engine.generate_agent_reply(self.db, self.agent, conv, "hello", "website", dry_run=True)
        summarize.assert_not_called()


if __name__ == "__main__":
    unittest.main()
