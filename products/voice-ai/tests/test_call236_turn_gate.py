"""Real call 236 (2026-10-05): five real caller turns of 3-6 words in
1.0-1.4s were dropped as "transcript_implausibly_long_for_audio" and the
caller got no reply. The check must still catch the fabricated transcripts
it was built for (about double the plausible length)."""

import unittest

from pathlib import Path

from app.services.conversation_policy_service import (
    build_response_instruction,
    is_wrong_language_for_tamil,
)
from app.services.realtime_input_gate import TurnAudioStats, validate_turn
from app.services.tamil_register import tamil_register_instruction


def _stats(duration_ms, voiced_frames, peak=1900.0):
    return TurnAudioStats(
        duration_ms=duration_ms, peak_rms=peak, average_rms=300.0,
        voiced_frames=voiced_frames, total_frames=max(voiced_frames, duration_ms // 20),
    )


class Call236TurnGateTests(unittest.TestCase):
    def test_real_call_236_turns_are_accepted(self):
        for duration_ms, voiced, text in (
            (1201, 17, "சரி அப்ப எப்ப ஆரம்பிக்கும்"),
            (1169, 11, "fees எவ்வளவு ஆகும் சொல்லுங்க"),
            (1436, 19, "office எங்க இருக்கு"),
            (1141, 17, "எனக்கு address வேணும் அனுப்புங்க"),
        ):
            ok, reason = validate_turn(text, _stats(duration_ms, voiced))
            self.assertTrue(ok, (text, reason))

    def test_fabricated_long_transcripts_are_still_rejected(self):
        # ~1s "seri" fabricated into a 10-word sentence.
        ok, reason = validate_turn(
            "I will send the details to your email support team right away",
            _stats(1000, 20),
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "transcript_implausibly_long_for_audio")
        # "hello? hello?" with a pause, fabricated into 9 words.
        ok, _ = validate_turn(
            "Can you tell me whether the course gives certification",
            _stats(2000, 30),
        )
        self.assertFalse(ok)


class Call236TamilModeEnglishReplyTests(unittest.TestCase):
    """Two Tamil-mode replies came out in plain English and were spoken."""

    def test_plain_english_sentence_is_wrong_language(self):
        self.assertTrue(is_wrong_language_for_tamil(
            "Enroll timing depends on the next batch schedule."))
        self.assertTrue(is_wrong_language_for_tamil(
            "I can't quote fees here; the counsellor confirms them."))

    def test_tanglish_and_short_english_are_fine(self):
        for sentence in (
            "Enroll timing அடுத்த batch schedule-ஐ பொறுத்து இருக்கு.",
            "Office Trichy-ல இருக்கு.",
            "Sure, okay.",
            "AI Systems Engineer",
        ):
            self.assertFalse(is_wrong_language_for_tamil(sentence), sentence)

    def test_guard_is_wired_into_the_realtime_bridge(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("is_wrong_language_for_tamil(sentence)", source)
        self.assertIn("done_reply_id in wrong_language_response_ids", source)
        self.assertIn("not pending_response_items", source)
        # Call 237: the retry must carry the turn's knowledge, or it answers
        # "I don't have the address" when the address is in the KB.
        self.assertIn('retry_context["instruction"] = turn_instruction_text', source)
        self.assertIn('retry_context.get("instruction", "")', source)


class Call236AcknowledgementTests(unittest.TestCase):
    """After "சரிங்க" the full office address was read out again."""

    def test_acknowledgement_does_not_re_answer(self):
        for text, language in (("சரிங்க.", "tamil"), ("ok", "english")):
            instruction = build_response_instruction(language, text, previous_answer="Office Trichy-ல")
            self.assertTrue("திரும்ப" in instruction or "Do not repeat" in instruction, text)
            self.assertNotIn("Customer கேட்ட latest question", instruction)

    def test_word_list_covers_call_236_forms(self):
        instruction = tamil_register_instruction("தமிழ்ல பேசுங்க")
        self.assertIn("பக்கத்துல (not அருகில்)", instruction)
        self.assertIn("தமிழ்ல (not தமிழில்)", instruction)


if __name__ == "__main__":
    unittest.main()
