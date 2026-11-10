"""Fixes from test call 341 (2026-10-16, Google voice)."""
import os
import unittest
from unittest.mock import MagicMock, patch

from app.services import google_tts_service as g
from app.services.conversation_end import farewell_instruction
from app.services.conversation_policy_service import build_response_instruction
from app.services.cut_reply import continuation_instruction, is_backchannel


class GoogleSymbolTests(unittest.TestCase):
    def test_symbols_are_spoken_naturally(self):
        self.assertEqual("120 plus hours, வாரத்துக்கு 5 sessions.", g.clean_for_google("120+ hours, வாரத்துக்கு 5 sessions…"))
        self.assertEqual("AI and Machine Learning, Data Science, Analytics", g.clean_for_google("AI & Machine Learning, Data Science/Analytics"))
        self.assertEqual("phone, WhatsApp number", g.clean_for_google("phone/WhatsApp number"))
        self.assertEqual("சரி. இது", g.clean_for_google("சரி. இது"))


class CutReplyTests(unittest.TestCase):
    def test_only_pure_acknowledgements_count(self):
        for text in ("ஓகே", "ஓகே.", "சரி", "ok", "hmm ok", "ம்"):
            self.assertTrue(is_backchannel(text), text)
        for text in ("டிஜிட்டல் மார்க்கெட்டிங்", "ok what is the fee", "நீங்க இன்னும் சொல்லி முடிக்கலியே?", ""):
            self.assertFalse(is_backchannel(text), text)

    def test_continuation_names_heard_and_full_answer(self):
        text = continuation_instruction("tamil", "இந்த course மூணு மாசம்", "இந்த course மூணு மாசம், 120+ hours")
        self.assertIn("120+ hours", text)
        self.assertIn("மீதி", text)


class AcknowledgementTests(unittest.TestCase):
    def test_does_not_ask_anything_else_twice(self):
        prev = "சரி, counselor callback-ல் confirm பண்ணிக்கலாம். வேற ஏதாவது தெரிஞ்சுக்கணுமா?"
        text = build_response_instruction("tamil", "சரி", previous_answer=prev)
        self.assertIn("Do not repeat", text)
        self.assertNotIn("'வேற ஏதாவது தெரிஞ்சுக்கணுமா?' மாதிரி ஒரு short", text)

    def test_first_ok_still_offers_help(self):
        text = build_response_instruction("tamil", "சரி", previous_answer="Office address: Trichy.")
        self.assertIn("A bare okay during an unfinished conversation does not end it", text)


class FarewellTests(unittest.TestCase):
    def test_no_odd_bye_word(self):
        self.assertNotIn("பைங்க", farewell_instruction("tamil"))


class LeadFallbackTests(unittest.TestCase):
    def test_openai_used_when_groq_rate_limited(self):
        from app.services import lead_extraction_service as le
        groq = MagicMock()
        groq.chat.completions.create.side_effect = RuntimeError("Error code: 429 rate_limit_exceeded")
        with patch.object(le, "client", groq), \
                patch("app.services.groq_service._chat_completion_via_openai", return_value='{"name": "Ravi", "lead_score": 60}'):
            out = le.extract_lead_fields("user: I want the AI course, my name is Ravi")
        self.assertEqual("Ravi", out["name"])
        self.assertEqual(60, out["lead_score"])


if __name__ == "__main__":
    unittest.main()
