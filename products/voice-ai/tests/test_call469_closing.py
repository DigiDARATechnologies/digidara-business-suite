import unittest
from datetime import datetime
from app.services.callback_time import callback_slot_instruction, IST
from app.services.conversation_policy_service import should_block_end_call
from app.api.openai_realtime import _validated_turn_instruction

class Call469ClosingTests(unittest.TestCase):
    def test_mixed_script_disconnect_does_not_veto_model_tool(self):
        words = "how will your team confirm budget, what next, call \u0915\u091f\u094d\u0b9f\u0bc1\u0baa\u0bcd\u0baa\u0ba3\u0bcd\u0ba3\u0bc1"
        self.assertFalse(should_block_end_call(words, "customer_goodbye", "tamil"))
        self.assertTrue(should_block_end_call("How do I change the date?", "customer_goodbye"))
        self.assertTrue(should_block_end_call("hello", "customer_goodbye"))

    def test_past_callback_is_not_confirmed_or_rolled_forward(self):
        now = datetime(2026, 11, 11, 22, 0, tzinfo=IST)
        rule = callback_slot_instruction("call me today at 6 pm", "english", now)
        self.assertIn("already passed", rule)
        self.assertIn("do not silently move", rule)
        future = callback_slot_instruction("call me tomorrow at 6 pm", "english", now)
        self.assertNotIn("already passed", future)
        self.assertIn("Confirm it as", future)

    def test_close_without_repeating_and_preserve_substantive_questions(self):
        rule = _validated_turn_instruction("what next?", "english", "The team will confirm")
        self.assertIn("Finish the workflow instead of looping", rule)
        self.assertIn("call end_call with customer_goodbye", rule)
        self.assertIn("not consent to end", rule)
        self.assertIn("new substantive question", rule)

if __name__ == "__main__": unittest.main()
