"""Real call 229 (2026-10-04): the configured greeting already ended with
"How can I help you today?" and the instruction asked for one more open
question, so the caller heard "how can I help" twice."""

import unittest

from app.api.openai_realtime import _greeting_instruction


class ReceptionistGreetingInstructionTests(unittest.TestCase):
    def test_greeting_that_already_asks_gets_no_second_question(self):
        text = _greeting_instruction(
            {}, "tamil", receptionist_greeting="Welcome to DigiDara. How can I help you today?",
        )
        self.assertIn("Do not add another question", text)
        self.assertNotIn("Then ask one short open question", text)

    def test_greeting_without_a_question_still_gets_one(self):
        text = _greeting_instruction({}, "english", receptionist_greeting="Welcome to DigiDara.")
        self.assertIn("Then ask one short open question", text)


if __name__ == "__main__":
    unittest.main()
