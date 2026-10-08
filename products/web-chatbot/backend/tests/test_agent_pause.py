import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

import ai_engine
from agent_pause import DEFAULT_AWAY_MESSAGE
from fakes import completion, fake_llm
from models import Message, TokenUsage
from test_ai_engine import EngineBase


class AgentPauseTests(EngineBase):
    def pause(self, message=None):
        self.agent.paused = True
        self.agent.paused_message = message
        self.db.commit()

    def send(self, conv, text, channel="website", **kw):
        with fake_llm(completion("AI reply")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, text, channel, **kw)
        return reply, llm

    def test_paused_website_agent_answers_with_the_away_message_and_never_calls_the_ai(self):
        self.pause("We are closed. Call us on +91 98765 43210.")
        before = self.balance()
        reply, llm = self.send(self.conversation(), "hello?")
        self.assertEqual(reply.text, "We are closed. Call us on +91 98765 43210.")
        self.assertEqual(reply.skipped_reason, ai_engine.SKIP_AGENT_PAUSED)
        llm.assert_not_called()
        self.assertEqual(self.balance(), before)  # nothing billed
        self.assertEqual(len(list(self.db.scalars(select(TokenUsage)))), 0)

    def test_default_message_is_used_when_the_owner_wrote_none(self):
        self.pause(None)
        reply, _ = self.send(self.conversation(), "hi")
        self.assertEqual(reply.text, DEFAULT_AWAY_MESSAGE)

    def test_website_keeps_answering_every_message_with_the_away_message(self):
        self.pause("Back soon")
        conv = self.conversation()
        self.assertEqual(self.send(conv, "one")[0].text, "Back soon")
        self.assertEqual(self.send(conv, "two")[0].text, "Back soon")

    def test_dm_channels_get_the_away_message_once_then_silence(self):
        self.pause("Call us")
        conv = self.conversation(channel="instagram", visitor="ig-1")
        first, _ = self.send(conv, "hi", channel="instagram")
        second, _ = self.send(conv, "anyone there?", channel="instagram")
        self.assertEqual(first.text, "Call us")
        self.assertIsNone(second.text)
        # both visitor messages were still stored for the owner
        texts = [m.text for m in self.db.scalars(select(Message).where(Message.sender == "visitor"))]
        self.assertEqual(sorted(texts), ["anyone there?", "hi"])

    def test_changing_the_message_sends_it_again_once(self):
        self.pause("First")
        conv = self.conversation(channel="whatsapp", visitor="wa-1")
        self.send(conv, "hi", channel="whatsapp")
        self.pause("Second")
        self.assertEqual(self.send(conv, "hello", channel="whatsapp")[0].text, "Second")

    def test_resuming_brings_the_ai_back(self):
        self.pause("Away")
        conv = self.conversation()
        self.send(conv, "hi")
        self.agent.paused = False
        self.db.commit()
        reply, llm = self.send(conv, "hi again")
        self.assertEqual(reply.text, "AI reply")
        llm.assert_called()

    def test_owner_test_chat_ignores_the_pause(self):
        self.pause("Away")
        reply, llm = self.send(self.conversation(channel="test"), "try me", dry_run=True)
        self.assertEqual(reply.text, "AI reply")
        llm.assert_called()


if __name__ == "__main__":
    unittest.main()
