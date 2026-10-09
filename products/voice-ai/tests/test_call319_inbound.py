"""Call 319 (9 Oct 2026, inbound): outbound-style greeting, three-part question unanswered."""

import inspect
import unittest

from app.api import openai_realtime
from app.livekit_agent import memory_kb
from app.api.openai_realtime import split_questions


class SplitTests(unittest.TestCase):
    def test_three_part_question_is_split(self):
        parts = split_questions(
            "எனக்கு உங்கள் location, அப்புறம் உங்கள் company name, அப்புறம் founder-க experience பற்றி சொல்ல முடியுமா?"
        )
        self.assertEqual(len(parts), 3)
        self.assertIn("location", parts[0])
        self.assertIn("founder", parts[2])

    def test_single_question_is_not_split(self):
        self.assertEqual(split_questions("மிஷின் லெர்னிங் பற்றி சொல்லுங்க"), [])
        self.assertEqual(split_questions("சரி, பேசலாம்."), [])

    def test_each_part_searched_and_rule_added(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn("for part in (question_parts or [transcript])", source)
        self.assertIn('turn_instruction_text += "\\n" + MULTI_QUESTION_RULE', source)


class ExpansionTests(unittest.TestCase):
    def test_tamil_script_machine_learning_and_founder(self):
        table = memory_kb._GENERAL_TA_EXPANSIONS
        self.assertIn("machine learning", table["மிஷின்"])
        self.assertIn("founder", table["பவுண்டர்"])
        self.assertIn("company", table["கம்பணி"])


class InboundGreetingTests(unittest.TestCase):
    def test_inbound_line_without_greeting_gets_a_receptionist_opener(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn("if receptionist and not receptionist_greeting:", source)
        self.assertIn('f"Thank you for calling {tenant_name}.', source)

    def test_receptionist_greeting_never_mentions_an_enquiry(self):
        text = openai_realtime._greeting_instruction(
            {"name": "Inbound caller"}, "tamil", "DigiDARA",
            "Thank you for calling DigiDARA. I am the AI voice assistant. How can I help you today?",
        )
        self.assertIn("Do not mention an outbound campaign", text)
        self.assertNotIn("Inbound caller", text)


if __name__ == "__main__":
    unittest.main()


class InterleaveTests(unittest.TestCase):
    def test_every_part_keeps_its_first_lines(self):
        merged = openai_realtime.interleave_knowledge(["a1\na2\na3", "", "c1"]).splitlines()
        self.assertEqual(merged[:3], ["a1", "c1", "a2"])
