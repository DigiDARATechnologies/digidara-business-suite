"""Call 324 (9 Oct 2026): "இல்ல, thank you" to "anything else?" got a retention offer;
"what do you teach?" got "no details" three times."""

import inspect
import unittest

from app.api import openai_realtime
from app.api.openai_realtime import asked_wrap_up_question
from app.services.conversation_policy_service import build_response_instruction


class WrapUpTests(unittest.TestCase):
    def test_wrap_up_questions_are_recognised(self):
        self.assertTrue(asked_wrap_up_question("இன்னும் ஏதாவது கேள்வி இருக்கா, இல்லையென்றால் call முடிக்கலாமா?"))
        self.assertTrue(asked_wrap_up_question("Is there anything else I can help with?"))
        self.assertFalse(asked_wrap_up_question("Python course பத்தி சொல்லட்டுமா?"))

    def test_no_retention_offer_after_a_wrap_up_question(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn(
            "if is_do_not_call_intent(text) or asked_wrap_up_question(recent_assistant_text):",
            source,
        )


class ConfirmedTopicsTests(unittest.TestCase):
    def test_campaign_topics_count_as_confirmed(self):
        self.assertIn("confirmed தான்", build_response_instruction("tamil", "Prompt Engineering-ல என்ன சொல்லித் தருவீங்க"))
        self.assertIn("never repeat that representative", build_response_instruction("english", "what do you teach in prompt engineering"))


if __name__ == "__main__":
    unittest.main()
