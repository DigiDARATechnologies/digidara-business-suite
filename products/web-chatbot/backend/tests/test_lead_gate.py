"""DM channels ask for the owner's required lead details BEFORE the AI conversation starts."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

import ai_engine
from fakes import completion, fake_llm
from models import Lead, Message, CrmOutboxEvent
from unittest.mock import patch
import json
from prompt_builder import VisitorProfile
from test_ai_engine import EngineBase

REQUIRED = [
    {"key": "name", "label": "Name", "type": "text", "mode": "required"},
    {"key": "email", "label": "Email", "type": "email", "mode": "optional"},
    {"key": "phone", "label": "Phone", "type": "phone", "mode": "required"},
]


class LeadGateTests(EngineBase):
    def setUp(self):
        super().setUp()
        self.agent.channel = "messenger"
        self.agent.lead_capture_fields = REQUIRED
        self.db.commit()
        self.conv = self.conversation(channel="messenger", visitor="m-1")

    def say(self, text, channel="messenger", profile=None, *llm_replies):
        """One visitor message; returns (reply text, whether the AI was called)."""
        self.db.add(Message(conversation_id=self.conv.id, tenant_id=self.tenant.id, sender="visitor", text=text))
        self.db.commit()
        with fake_llm(*(llm_replies or (completion("AI answer"),))) as llm:
            reply = ai_engine.generate_agent_reply(
                self.db, self.agent, self.conv, text, channel, profile, user_message_saved=True
            )
        return reply.text, llm.called

    def lead(self):
        return self.db.scalar(select(Lead))


    def test_messenger_and_instagram_phone_capture_queues_without_sending(self):
        for channel in ("messenger","instagram"):
            with self.subTest(channel=channel):
                self.agent.channel=channel
                self.db.commit()
                self.conv=self.conversation(channel=channel,visitor=f"crm-{channel}")
                with patch("crm_outbox_service.httpx.post") as post:
                    self.say("hi",channel=channel)
                    self.say("Sanjay",channel=channel)
                    self.say("+919876543210",channel=channel)
                post.assert_not_called()
                lead=self.db.scalar(select(Lead).where(Lead.conversation_id==self.conv.id))
                event=self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==lead.id))
                self.assertIsNotNone(event)
                self.assertEqual(event.status,"pending")
                self.assertEqual(json.loads(event.payload_json)["channel"],channel)
                self.assertEqual(json.loads(event.payload_json)["phone"],"+919876543210")

    def test_asks_each_required_detail_in_turn_before_the_ai_speaks(self):
        text, ai_called = self.say("hi")
        self.assertIn("your name", text)
        self.assertFalse(ai_called)

        text, ai_called = self.say("Sanjay")
        self.assertIn("Thanks Sanjay", text)
        self.assertIn("phone", text)
        self.assertFalse(ai_called)

        # The last required answer hands the chat to the AI, which answers in the same turn.
        text, ai_called = self.say("98765 43210")
        self.assertEqual(text, "AI answer")
        self.assertTrue(ai_called)
        lead = self.lead()
        self.assertEqual(lead.name, "Sanjay")
        self.assertEqual(lead.phone, "+919876543210")

    def test_optional_fields_never_block_the_chat(self):
        self.say("hi")
        self.say("Sanjay")
        self.say("+919876543210")
        self.assertIsNone(self.lead().email)
        text, ai_called = self.say("what are your courses?")
        self.assertTrue(ai_called)
        self.assertEqual(text, "AI answer")

    def test_a_bad_answer_is_rejected_and_asked_again(self):
        self.say("hi")
        self.say("Sanjay")
        text, ai_called = self.say("12345")
        self.assertIn("valid phone number", text)
        self.assertTrue(text.endswith("Please try again."))
        self.assertFalse(ai_called)
        self.assertIsNone(self.lead().phone)
        text, ai_called = self.say("+919876543210")
        self.assertTrue(ai_called)
        self.assertEqual(self.lead().phone, "+919876543210")

    def test_a_visitor_who_keeps_refusing_is_not_stuck(self):
        self.say("hi")
        self.say("what are the fees?")  # a question instead of a name -> rejected once
        self.say("what are the fees??")  # rejected twice
        text, ai_called = self.say("what are the fees???")
        self.assertTrue(ai_called)
        self.assertEqual(text, "AI answer")

    def test_a_known_profile_name_is_not_asked_again(self):
        text, ai_called = self.say("hi", "instagram", VisitorProfile(name="Meera"))
        self.assertIn("phone", text)
        self.assertNotIn("your name", text)

    def test_whatsapp_never_asks_for_the_number_it_already_has(self):
        self.agent.channel = "whatsapp"
        self.db.commit()
        self.conv = self.conversation(channel="whatsapp", visitor="919800000000")
        text, _ = self.say("hi", "whatsapp", VisitorProfile(phone="919800000000"))
        self.assertIn("your name", text)
        text, ai_called = self.say("Meera", "whatsapp", VisitorProfile(phone="919800000000"))
        self.assertTrue(ai_called)

    def test_website_is_not_gated_by_the_bot(self):
        self.agent.channel = "website"
        self.db.commit()
        conv = self.conversation(channel="website", visitor="w-1")
        with fake_llm(completion("Hello!")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "hi", "website")
        self.assertTrue(llm.called)
        self.assertEqual(reply.text, "Hello!")

    def test_no_required_fields_means_a_normal_conversation(self):
        self.agent.lead_capture_fields = [{"key": "email", "label": "Email", "type": "email", "mode": "optional"}]
        self.db.commit()
        text, ai_called = self.say("hi")
        self.assertTrue(ai_called)

    def test_capture_off_means_a_normal_conversation(self):
        self.agent.lead_capture_fields = None
        self.db.commit()
        text, ai_called = self.say("hi")
        self.assertTrue(ai_called)
        self.assertIsNone(self.lead())

    def test_gate_replies_cost_no_tokens(self):
        before = self.balance()
        self.say("hi")
        self.say("Sanjay")
        self.assertEqual(self.balance(), before)


class TeamAlertBeforeDetailsTests(EngineBase):
    """The company's team hears about a WhatsApp lead on the first message, while the bot is still asking
    for the remaining required details -- not only once the customer finishes answering."""

    say = LeadGateTests.say

    def setUp(self):
        super().setUp()
        self.agent.channel = "whatsapp"
        self.agent.lead_capture_fields = [
            {"key": "name", "label": "Name", "type": "text", "mode": "required"},
            {"key": "email", "label": "Email", "type": "email", "mode": "required"},
        ]
        self.db.commit()
        self.conv = self.conversation(channel="whatsapp", visitor="919999999999")

    def test_first_message_queues_the_alert_before_the_details_questions(self):
        profile = VisitorProfile(name="Rahul", phone="+919999999999")
        with patch("ai_engine.queue_team_alert") as queue:
            text, ai_called = self.say("hi", "whatsapp", profile)
        self.assertIn("email", text)  # still asking for the email...
        self.assertFalse(ai_called)
        queue.assert_called_once()  # ...but the team alert is already on its way
        lead = queue.call_args.args[1]
        self.assertEqual((lead.name, lead.phone), ("Rahul", "+919999999999"))


if __name__ == "__main__":
    unittest.main()
