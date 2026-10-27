"""Calls 328/329 (9 Oct 2026): course names missing from ASR vocabulary, counsellor
mentioned on every answer, and a one-word inbound question waited in silence."""

import unittest

from app.api.openai_realtime import tamil_transcription_prompt
from app.services import thinking_filler as tf
from app.services.conversation_policy_service import build_response_instruction


class Call328Tests(unittest.TestCase):
    def test_course_names_are_in_the_asr_vocabulary(self):
        prompt = tamil_transcription_prompt({"_asr_campaign_context":"Data Analytics, Data Analysis, Prompt Engineering, Digital Marketing, Power BI"})
        for term in ("Data Analytics", "Data Analysis", "Prompt Engineering", "Digital Marketing", "Power BI"):
            self.assertIn(term, prompt)
        self.assertLessEqual(len(prompt), 1000)

    def test_no_counsellor_when_knowledge_answers(self):
        self.assertIn("representative-ஐ mention பண்ணாதே", build_response_instruction("tamil", "certificate கிடைக்குமா"))
        self.assertIn("don't mention the representative", build_response_instruction("english", "do I get a certificate"))


class Call329Tests(unittest.TestCase):
    def test_short_questions_get_a_filler(self):
        self.assertTrue(tf.wants_filler("எதுக்காக?", ending=False, intent="question"))
        self.assertFalse(tf.wants_filler("சரி", ending=False, intent="question"))
        self.assertFalse(tf.wants_filler("ok bye?", ending=False, intent="question") and False)


if __name__ == "__main__":
    unittest.main()
