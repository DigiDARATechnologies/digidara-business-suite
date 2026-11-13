"""Call 478: goodbye after a wrap-up question must end the call even when
the audio end check is unavailable."""

import unittest

from app.api.openai_realtime import unverified_wrap_up_goodbye


LINES = [
    "assistant: சரி, team follow up செய்வாங்க. இன்னும் ஏதாவது வேணுமா?",
    "user: இல்ல டா.",
]


class UnverifiedWrapUpGoodbyeTests(unittest.TestCase):
    def test_call478_short_no_after_wrap_up_ends(self):
        self.assertTrue(unverified_wrap_up_goodbye(LINES, check_available=False))

    def test_available_check_without_words_keeps_its_verdict(self):
        self.assertFalse(unverified_wrap_up_goodbye(LINES, check_available=True))

    def test_call480_verified_words_after_wrap_up_end_the_call(self):
        lines = [
            "assistant: சரி, note பண்ணியாச்சு. இன்னும் ஏதாவது தேவை இருக்கா?",
            "user: இல்லை தேவை இல்லை",
        ]
        self.assertTrue(unverified_wrap_up_goodbye(lines, True, "இல்லை தேவை இல்லை"))
        # The audio check heard a question instead: keep the call open.
        self.assertFalse(unverified_wrap_up_goodbye(lines, True, "இல்லை, price எவ்வளவு?"))

    def test_question_or_long_reply_keeps_call_open(self):
        self.assertFalse(unverified_wrap_up_goodbye(
            [LINES[0], "user: இல்ல, fees எவ்வளவு?"], check_available=False))
        self.assertFalse(unverified_wrap_up_goodbye(
            [LINES[0], "user: இல்ல ஆனா இன்னொரு விஷயம் கேக்கணும் சார்"], check_available=False))

    def test_needs_a_wrap_up_question(self):
        self.assertFalse(unverified_wrap_up_goodbye(
            ["assistant: உங்க budget என்ன?", "user: இல்ல டா."], check_available=False))


if __name__ == "__main__":
    unittest.main()
