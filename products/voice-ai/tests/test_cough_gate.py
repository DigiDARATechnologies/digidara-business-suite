import unittest

from app.services.realtime_input_gate import (
    TurnAudioStats, validate_turn,
)


class CoughGateTests(unittest.TestCase):
    """Call 473: coughs cut the assistant off and were transcribed as words."""

    def test_single_word_from_cough_length_audio_is_rejected(self):
        stats = TurnAudioStats(duration_ms=600, peak_rms=5000, average_rms=1500,
                               voiced_frames=12, total_frames=30)
        self.assertEqual(validate_turn("நவம்பர்", stats), (False, "probable_cough_or_blip"))

    def test_short_yes_no_reply_is_still_accepted(self):
        stats = TurnAudioStats(duration_ms=600, peak_rms=5000, average_rms=1500,
                               voiced_frames=12, total_frames=30)
        self.assertEqual(validate_turn("சரி", stats), (True, "accepted"))

    def test_single_word_with_real_speech_length_is_accepted(self):
        stats = TurnAudioStats(duration_ms=900, peak_rms=3000, average_rms=1500,
                               voiced_frames=30, total_frames=45)
        self.assertEqual(validate_turn("சென்னை", stats), (True, "accepted"))


class CoughResumeWiringTests(unittest.TestCase):
    def test_rejected_cough_after_barge_in_resumes_assistant(self):
        import pathlib
        src = pathlib.Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn('reason == "probable_cough_or_blip"', src)
        self.assertIn("cut off by a background noise", src)


if __name__ == "__main__":
    unittest.main()
