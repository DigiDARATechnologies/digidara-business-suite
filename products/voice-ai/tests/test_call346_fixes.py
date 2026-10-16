"""Fixes from test call 346 (2026-10-16, Google voice)."""
import unittest

from app.api.openai_realtime import _greeting_instruction
from app.services.conversation_policy_service import classify_intent, resolve_named_language


class LanguageSwitchTests(unittest.TestCase):
    def test_tamil_script_english_request_is_a_switch(self):
        text = "ஓகே, கென் வீ டாக் இன் இங்கிலிஷ்?"
        self.assertEqual("english", resolve_named_language(text))
        self.assertEqual("language_switch", classify_intent(text, "tamil"))

    def test_existing_forms_still_work(self):
        self.assertEqual("english", resolve_named_language("இங்கிலீஷ்ல பேசுங்க"))
        self.assertEqual("language_switch", classify_intent("can we talk in English?", "tamil"))
        self.assertEqual("tamil", resolve_named_language("தமிழ்ல பேசலாமா?"))


class GreetingTests(unittest.TestCase):
    def test_tamil_receptionist_greeting_demands_tamil_script(self):
        text = _greeting_instruction({}, "tamil", receptionist_greeting="Thank you for calling. How can I help you today?")
        self.assertIn("Tamil script", text)

    def test_english_greeting_unchanged(self):
        text = _greeting_instruction({}, "english", receptionist_greeting="Thank you for calling. How can I help you today?")
        self.assertNotIn("Tamil script", text)


class SourceGuardTests(unittest.TestCase):
    """The realtime bridge is one large closure; guard the two call-346 fixes in source."""

    def setUp(self):
        import inspect
        from app.api import openai_realtime
        self.src = inspect.getsource(openai_realtime)

    def test_preopened_session_is_bound_to_its_reply(self):
        self.assertIn("bind_session_to_reply(sarvam_session, response_id, timing_item_id, playback_item_id)", self.src)
        self.assertIn('ctx["response_id"] not in interrupted_response_ids', self.src)

    def test_silence_timer_waits_for_pending_voice_and_restarts_after_playback(self):
        self.assertIn("voice_work_pending = tts_finalizes_pending > 0 or not sarvam_speak_queue.empty()", self.src)
        self.assertIn("# Reply finished playing: the caller's silence starts now.", self.src)


if __name__ == "__main__":
    unittest.main()


class Call350Tests(unittest.TestCase):
    def setUp(self):
        import inspect
        from app.api import openai_realtime
        self.src = inspect.getsource(openai_realtime)

    def test_greeting_immunity_lasts_until_its_audio_has_played(self):
        self.assertIn("or (external_voice_tts_enabled() and not greeting_completed.is_set())", self.src)

    def test_no_self_narration_and_no_check_filler(self):
        from app.api.openai_realtime import NO_CHECK_PROMISE_RULE
        from app.services.thinking_filler import FILLERS
        self.assertIn("Never describe your own thinking", NO_CHECK_PROMISE_RULE)
        self.assertNotIn("Let me check.", FILLERS["english"])
