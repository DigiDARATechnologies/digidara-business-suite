"""8 Oct 2026: a short spoken acknowledgement while the AI works out its reply (all tenants)."""

import inspect
import unittest
from unittest.mock import patch

from app.api import openai_realtime
from app.services import thinking_filler as tf


class WantsFillerTests(unittest.TestCase):
    def test_real_questions_get_a_filler(self):
        self.assertTrue(tf.wants_filler("ஆபீஸ் அட்ரஸ் சொல்ல முடியுமா?", ending=False, intent="question"))
        self.assertTrue(tf.wants_filler("what is the fee for data science", ending=False, intent="question"))

    def test_short_acks_endings_and_declines_do_not(self):
        self.assertFalse(tf.wants_filler("சரி ஓகே", ending=False, intent="question"))
        self.assertFalse(tf.wants_filler("thank you so much bye", ending=True, intent="end_call"))
        self.assertFalse(tf.wants_filler("எனக்கு interest இல்ல சார்", ending=False, intent="not_interested"))
        self.assertFalse(tf.wants_filler("please stop talking now", ending=False, intent="stop"))

    def test_no_filler_when_the_caller_is_closing(self):
        for text in ("Sir, okay, thank you", "சரி ஓகே நன்றி சார்", "ok bye see you", "தேவை இல்லை இப்போ"):
            self.assertFalse(tf.wants_filler(text, ending=False, intent="question"), text)
        self.assertTrue(tf.wants_filler("okay, what is the fee?", ending=False, intent="question"))

    def test_fillers_are_generic_for_every_tenant(self):
        for clips in tf.FILLERS.values():
            for text in clips:
                self.assertNotIn("DigiDARA", text)
                self.assertLessEqual(len(text.split()), 3)


class CacheTests(unittest.TestCase):
    def setUp(self):
        tf._cache.clear()
        tf._rotation.clear()

    def test_nothing_played_until_clips_exist(self):
        with patch.object(tf, "resolve_elevenlabs_voice_id", return_value="v"), \
             patch.object(tf, "resolve_voice_speed", return_value=0.9):
            self.assertIsNone(tf.next_filler("tamil"))

    def test_rotates_between_cached_clips(self):
        with patch.object(tf, "resolve_elevenlabs_voice_id", return_value="v"), \
             patch.object(tf, "resolve_voice_speed", return_value=0.9):
            for i, text in enumerate(tf.FILLERS["tamil"]):
                tf._cache[("tamil", "v", 0.9, text)] = [bytes([i])]
            played = [tf.next_filler("tamil")[0] for _ in range(3)]
            self.assertEqual(len(set(played)), 3)

    def test_cache_is_per_voice_and_speed(self):
        with patch.object(tf, "resolve_elevenlabs_voice_id", return_value="v"), \
             patch.object(tf, "resolve_voice_speed", return_value=0.9):
            tf._cache[("tamil", "v", 0.9, tf.FILLERS["tamil"][0])] = [b"x"]
        with patch.object(tf, "resolve_elevenlabs_voice_id", return_value="other-voice"), \
             patch.object(tf, "resolve_voice_speed", return_value=0.9):
            self.assertIsNone(tf.next_filler("tamil"))


class WiringTests(unittest.TestCase):
    def setUp(self):
        self.source = inspect.getsource(openai_realtime)

    def test_played_only_if_the_reply_has_not_started(self):
        player = self.source[self.source.index("async def play_thinking_filler"):]
        player = player[: player.index("def schedule_thinking_filler")]
        self.assertIn('timing.get("first_tts_text_ms") is not None', player)
        self.assertIn('timing.get("first_plivo_audio_ms") is not None', player)
        self.assertIn("async with plivo_audio_lock:", player)

    def test_wired_for_tamil_and_english_and_never_interleaves(self):
        self.assertEqual(self.source.count("schedule_thinking_filler("), 3)  # def + Tamil + English
        self.assertIn("async with plivo_audio_lock:\n                    await websocket.send_json(", self.source)
        self.assertIn("thinking_filler.warm(language)", self.source)


if __name__ == "__main__":
    unittest.main()
