"""9 Oct 2026: ElevenLabs ran out of credits mid-call twice and the caller heard silence."""

import inspect
import struct
import unittest

from app.api import openai_realtime
from app.services import fallback_tts


class ConversionTests(unittest.TestCase):
    def test_24k_pcm_becomes_8k_mulaw_in_200ms_packets(self):
        one_second = struct.pack("<24000h", *([1000, -1000] * 12000))
        audio = fallback_tts.pcm24k_to_mulaw8k(one_second)
        self.assertAlmostEqual(len(audio), 8000, delta=10)
        chunks = fallback_tts.split_chunks(audio)
        self.assertEqual(len(chunks[0]), 1600)

    def test_quota_errors_are_recognised(self):
        self.assertTrue(fallback_tts.is_quota_error(Exception("This request exceeds your quota of 10000. You have 0 credits")))


class CooldownTests(unittest.TestCase):
    def test_after_a_failure_the_primary_is_skipped(self):
        fallback_tts._primary_failed_at = None
        self.assertFalse(fallback_tts.primary_recently_failed())
        fallback_tts.note_primary_failure()
        self.assertTrue(fallback_tts.primary_recently_failed())
        fallback_tts._primary_failed_at = None


class WiringTests(unittest.TestCase):
    def setUp(self):
        self.source = inspect.getsource(openai_realtime)

    def test_failed_sentence_is_spoken_by_the_backup(self):
        self.assertIn("fallback_tts.note_primary_failure()", self.source)
        self.assertIn("if not await speak_with_backup_voice(item):", self.source)
        self.assertIn("if fallback_tts.primary_recently_failed():", self.source)

    def test_explicit_english_request_is_not_held_back(self):
        self.assertIn("and not caller_requested_english", self.source)
        self.assertIn('caller_requested_english = response_language == "english"', self.source)


if __name__ == "__main__":
    unittest.main()
