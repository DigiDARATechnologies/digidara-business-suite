"""Call 318 (9 Oct 2026): "செவ்வாய் 10 மணி" (Tuesday 10 AM) was confirmed as Sunday."""

import inspect
import unittest
from datetime import datetime

from app.api import openai_realtime
from app.services import call_log_service, thinking_filler
from app.services.callback_time import IST, callback_slot_instruction, parse_callback_slot

NOW = datetime(2026, 10, 9, 11, 20, tzinfo=IST)  # a Friday


class ParseTests(unittest.TestCase):
    def test_tamil_weekday_and_time(self):
        slot = parse_callback_slot("செவ்வாய் 10 மணிக்கு", NOW)
        self.assertEqual(slot.english(), "Tuesday 13 Oct, 10:00 AM")
        self.assertIn("செவ்வாய்க்கிழமை", slot.tamil())

    def test_tanglish_and_english_days(self):
        self.assertEqual(parse_callback_slot("பிரைடே சொல்லுங்க", NOW).day.isoformat(), "2026-10-16")
        self.assertEqual(parse_callback_slot("call me Monday at 4 pm", NOW).english(), "Monday 12 Oct, 4:00 PM")

    def test_relative_days_and_word_numbers(self):
        self.assertEqual(parse_callback_slot("நாளைக்கு மாலை அஞ்சு மணி", NOW).english(), "Saturday 10 Oct, 5:00 PM")
        self.assertEqual(parse_callback_slot("tomorrow morning", NOW).english(), "Saturday 10 Oct, morning")

    def test_bare_hours_default_to_working_hours(self):
        self.assertEqual(parse_callback_slot("3 மணிக்கு", NOW).hour, 15)
        self.assertEqual(parse_callback_slot("10 மணி", NOW).hour, 10)

    def test_no_slot_in_ordinary_sentences(self):
        for text in ("course 3 மாசம் தானா?", "I am interested in Python", "fees எவ்வளவு"):
            self.assertIsNone(parse_callback_slot(text, NOW), text)


class InstructionTests(unittest.TestCase):
    def test_full_slot_is_confirmed_not_re_asked(self):
        rule = callback_slot_instruction("செவ்வாய் 10 மணி", "tamil", NOW)
        self.assertIn("Tuesday 13 Oct, 10:00 AM", rule)
        self.assertIn("never change", rule)
        self.assertIn("do not ask for the time again", rule)

    def test_day_only_asks_time_once(self):
        self.assertIn("Ask once for the time", callback_slot_instruction("Friday", "english", NOW))

    def test_wired_into_every_turn(self):
        source = inspect.getsource(openai_realtime._validated_turn_instruction)
        from unittest.mock import patch
        with patch.object(openai_realtime, "callback_slot_instruction", return_value="SLOT CHECK") as slot:
            instruction = openai_realtime._validated_turn_instruction("tomorrow at 10 am", "english", "What callback time works for you?")
        self.assertIn("SLOT CHECK", instruction)
        self.assertEqual(slot.call_args.args, ("tomorrow at 10 am", "english"))
        with patch.object(openai_realtime, "callback_slot_instruction") as slot:
            openai_realtime._validated_turn_instruction("What is included?", "english", "")
        slot.assert_not_called()


class SideFixTests(unittest.TestCase):
    def test_tamil_filler_does_not_double_the_replys_own_sari(self):
        for text in thinking_filler.FILLERS["tamil"]:
            self.assertNotIn("சரி", text)

    def test_status_thread_passes_tenant(self):
        source = inspect.getsource(call_log_service)
        self.assertIn('updated_log.get("tenant_id")', source)


if __name__ == "__main__":
    unittest.main()
