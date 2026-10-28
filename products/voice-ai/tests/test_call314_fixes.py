"""Call 314 (9 Oct 2026): double question, pitch-as-summary, no next step, guessed words."""

import inspect
import unittest

from app.api import openai_realtime
from app.services import conversation_end
from app.services.conversation_policy_service import (
    build_response_instruction,
    is_backchannel,
    is_summary_request,
)


class BackchannelTests(unittest.TestCase):
    def test_filler_sounds_are_backchannels(self):
        for text in ("அம்மா", "ம்ம்", "Hmm.", "ம்ம் ம்ம்", "umm"):
            self.assertTrue(is_backchannel(text), text)

    def test_real_answers_are_not(self):
        for text in ("Yes.", "ஆமா", "சரி", "இல்ல", "அம்மா fees எவ்வளவு?", "Python course", ""):
            self.assertFalse(is_backchannel(text), text)

    def test_ignored_only_right_after_a_question(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn(
            'if is_backchannel(transcript) and recent_assistant_text.rstrip().endswith("?"):',
            source,
        )


class SummaryTests(unittest.TestCase):
    def test_detects_summary_requests(self):
        self.assertTrue(is_summary_request("எனக்கு சம்மரி மாதிரி குடுங்க, என்ன கேட்டேன்?"))
        self.assertTrue(is_summary_request("Can you summarize what I asked?"))
        self.assertFalse(is_summary_request("Python course fees?"))

    def test_summary_restates_only_the_callers_words(self):
        ta = build_response_instruction("tamil", "என்ன பேசினேன் சம்மரி சொல்லுங்க")
        self.assertIn("அவங்க சொன்னதை மட்டும்", ta)
        en = build_response_instruction("english", "give me a summary of what I said")
        self.assertIn("Add none of your pitch", en)


class NextStepAndClarifyTests(unittest.TestCase):
    def test_farewell_never_manufactures_callback_consent(self):
        for language in ("tamil", "english"):
            self.assertIn("Do not promise", conversation_end.farewell_instruction(language))
            self.assertNotIn("counsellor will call", conversation_end.farewell_instruction(language))

    def test_unclear_personal_words_are_confirmed_not_assumed(self):
        self.assertIn("confirm பண்ணு", build_response_instruction("tamil", "நான் மீன் விற்கிறேன்"))
        self.assertIn("confirm it once", build_response_instruction("english", "I do fish sales"))


if __name__ == "__main__":
    unittest.main()
