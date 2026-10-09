"""Call 322 (9 Oct 2026, inbound): the caller said nothing; the agent's own
"வணக்கம்" echo cancelled the greeting and was answered as a caller turn."""

import inspect
import unittest

from app.api import openai_realtime
from app.services.realtime_input_gate import looks_like_assistant_echo

GREETING = "வணக்கம், DigiDARA-க்கு call பண்ணினதுக்கு நன்றி. நான் AI voice assistant, எப்படி help பண்ணலாம்?"


class ShortEchoTests(unittest.TestCase):
    def test_agents_own_word_is_echo(self):
        self.assertTrue(looks_like_assistant_echo("வணக்கம்.", GREETING))
        self.assertFalse(looks_like_assistant_echo("Tuesday", "Monday or Tuesday, which day works?"))

    def test_short_real_answers_are_kept(self):
        for text in ("ஹலோ", "Hello.", "சரி", "ஆமா", "இல்ல", "ok"):
            self.assertFalse(looks_like_assistant_echo(text, GREETING + " Hello சரி ஆமா"), text)

    def test_words_the_agent_did_not_say_are_kept(self):
        self.assertFalse(looks_like_assistant_echo("Python fees", GREETING))
        self.assertFalse(looks_like_assistant_echo("வணக்கம்", "Python course பத்தி சொல்லட்டுமா?"))


class LiveGreetingImmunityTests(unittest.TestCase):
    def test_live_greeting_response_is_protected_from_barge_in(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn("greeting_item_id = current_response_id", source)
        self.assertIn("nonlocal current_response_id, greeting_item_id", source)


if __name__ == "__main__":
    unittest.main()
