"""Google voice usage is recorded; cache-friendly turn instructions are opt-in."""
import inspect
import os
import unittest
from unittest.mock import patch

from app.api import openai_realtime as rt


class TurnInstructionModeTests(unittest.TestCase):
    def test_default_is_unchanged_behaviour(self):
        with patch.dict(os.environ, {"OPENAI_TURN_INSTRUCTION_MODE": ""}):
            self.assertEqual("instructions", rt.turn_instruction_mode())
        with patch.dict(os.environ, {"OPENAI_TURN_INSTRUCTION_MODE": "nonsense"}):
            self.assertEqual("instructions", rt.turn_instruction_mode())

    def test_item_mode_opt_in(self):
        with patch.dict(os.environ, {"OPENAI_TURN_INSTRUCTION_MODE": "item"}):
            self.assertEqual("item", rt.turn_instruction_mode())


class SourceGuards(unittest.TestCase):
    def setUp(self):
        self.src = inspect.getsource(rt)

    def test_google_voice_usage_is_recorded(self):
        self.assertIn('if tts_provider in {"sarvam", "elevenlabs", "google"}:', self.src)

    def test_turn_notes_are_deleted_after_the_reply(self):
        self.assertIn('"type": "conversation.item.delete"', self.src)
        self.assertIn("pending_turn_notes.append(note_id)", self.src)

    def test_platform_admin_counts_every_voice_provider(self):
        from app.api import platform_admin
        self.assertIn("service='speech_synthesis'", inspect.getsource(platform_admin))


if __name__ == "__main__":
    unittest.main()
