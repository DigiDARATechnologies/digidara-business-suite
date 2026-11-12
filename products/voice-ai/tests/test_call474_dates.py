import pathlib
import unittest

from app.api.openai_realtime import tamil_transcription_prompt, TRANSCRIPTION_PROMPT_MAX_CHARS


class Call474DateTests(unittest.TestCase):
    """Call 474: 'next week ... 19' took 3 minutes; '5 passengers' was invented;
    '19th' was spoken as '19 ... th'."""

    def setUp(self):
        self.policy = pathlib.Path("app/services/conversation_policy_service.py").read_text(encoding="utf-8")

    def test_relative_dates_are_resolved_not_re_asked(self):
        self.assertIn("Resolve dates yourself from today's date", self.policy)
        self.assertIn("Never ask for the year of a near-future date", self.policy)

    def test_deferred_or_unclear_answers_are_never_filled_in(self):
        self.assertIn("Never invent a value", self.policy)

    def test_dates_are_spoken_as_words(self):
        self.assertIn("never say '19th'", self.policy)

    def test_asr_prompt_has_tamil_number_vocabulary_and_fits(self):
        prompt = tamil_transcription_prompt({"_asr_business_name": "Gia Holidays",
                                             "_asr_campaign_context": "x" * 200,
                                             "investigated_course": "y" * 120})
        self.assertIn("பத்தொன்பது(19)", prompt)
        self.assertTrue(prompt.endswith("}"), "business context must not be truncated")
        self.assertLessEqual(len(prompt), TRANSCRIPTION_PROMPT_MAX_CHARS)


if __name__ == "__main__":
    unittest.main()
