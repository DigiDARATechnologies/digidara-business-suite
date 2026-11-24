"""The caller only ever hears a female voice (24 Nov 2026: a call was
reported switching from a female to a male voice)."""

import os
import unittest
from unittest.mock import patch

from app.api import gemini_live as gl
from app.services import gemini_service, gemini_voices


class FemaleVoiceTests(unittest.TestCase):
    def test_every_known_gemini_voice_is_classified_once(self):
        self.assertFalse(gemini_voices.FEMALE_GEMINI_VOICES & gemini_voices.MALE_GEMINI_VOICES)
        self.assertEqual(gemini_voices.FEMALE_GEMINI_VOICES | gemini_voices.MALE_GEMINI_VOICES,
                         gemini_service.VALID_GEMINI_VOICES)

    def test_female_voices_are_kept(self):
        for name in ("Kore", "Aoede", "Leda", "Sulafat", "  zephyr  ", "Despina # comment"):
            self.assertIn(gemini_voices.female_voice(name), gemini_voices.FEMALE_GEMINI_VOICES)
        self.assertEqual(gemini_voices.female_voice(" aoede "), "Aoede")

    def test_male_unknown_or_empty_becomes_kore(self):
        for name in ("Puck", "Charon", "Fenrir", "Orus", "orus", "NotAVoice", "", None):
            self.assertEqual(gemini_voices.female_voice(name), "Kore")


class LiveCallVoiceTests(unittest.TestCase):
    def test_live_call_never_uses_a_male_voice(self):
        for configured, expected in (("Puck", "Kore"), ("Charon", "Kore"), ("Aoede", "Aoede"), ("", "Kore")):
            with patch.dict(os.environ, {"GEMINI_LIVE_VOICE": configured}):
                self.assertEqual(gl.gemini_live_voice(), expected)

    def test_setup_always_sends_a_female_voice(self):
        for given in ("Kore", "Fenrir", ""):
            setup = gl.build_setup_message("R", model="models/m", voice=given)["setup"]
            name = setup["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"]
            self.assertIn(name, gemini_voices.FEMALE_GEMINI_VOICES)

    def test_instructions_keep_one_female_voice(self):
        rules = gl.GEMINI_SPEAKING_RULES
        self.assertIn("You are a woman", rules)
        self.assertIn("Never switch to a male voice", rules)


class TtsVoiceTests(unittest.TestCase):
    def test_tts_never_uses_a_male_voice(self):
        self.assertEqual(gemini_service._gemini_voice("Puck"), "Kore")
        self.assertEqual(gemini_service._gemini_voice("Leda"), "Leda")
        with patch.dict(os.environ, {"TAMIL_TTS_SPEAKER": "Charon"}):
            self.assertEqual(gemini_service._gemini_voice(None), "Kore")

    def test_greeting_preview_uses_the_call_voice(self):
        import inspect
        from app.services import greeting_preview_service
        src = inspect.getsource(greeting_preview_service._render_gemini)
        self.assertIn("gemini_live_voice()", src)


if __name__ == "__main__":
    unittest.main()
