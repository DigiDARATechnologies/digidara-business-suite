"""Call 478: goodbye after a wrap-up question must end the call even when
the audio end check is unavailable."""

import unittest

from app.api.openai_realtime import last_assistant_line_before_caller, unverified_wrap_up_goodbye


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


    def test_call481_long_no_with_wait_for_team_ends(self):
        lines = [
            "assistant: வேற ஏதாவது உதவி வேணுமா?",
            "user: இல்லை எனக்கு வேற எதுவும் வேண்டாம், team follow up கால் பண்ணட்டும் நா wait பண்றேன்.",
        ]
        self.assertTrue(unverified_wrap_up_goodbye(lines, True, lines[1][6:]))

    def test_last_assistant_line_is_passed_to_audio_check(self):
        self.assertEqual(last_assistant_line_before_caller(LINES), LINES[0][11:])


class AudioCheckContextTests(unittest.TestCase):
    def test_question_context_is_sent_to_the_judge(self):
        from unittest.mock import patch
        from app.services import call_end_verification as cev
        sent = {}

        class Resp:
            def raise_for_status(self):
                pass

            def json(self):
                return {"choices": [{"message": {"content": '{"end_confirmed": true, "caller_words": "இல்ல"}'}}]}

        def fake_post(url, headers, json, timeout):
            sent.update(json)
            return Resp()

        with patch.object(cev.requests, "post", side_effect=fake_post):
            result = cev.verify_caller_ending(bytes([255]) * 800, "k", "இன்னும் ஏதாவது வேணுமா?")
        self.assertTrue(result["end_confirmed"])
        contents = [m["content"] for m in sent["messages"] if m["role"] == "system"]
        self.assertTrue(any("இன்னும் ஏதாவது வேணுமா?" in c for c in contents))
        self.assertEqual(sent["messages"][-1]["role"], "user")


if __name__ == "__main__":
    unittest.main()
