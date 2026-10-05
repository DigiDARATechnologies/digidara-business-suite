"""Real call 236 (2026-10-05): five real caller turns of 3-6 words in
1.0-1.4s were dropped as "transcript_implausibly_long_for_audio" and the
caller got no reply. The check must still catch the fabricated transcripts
it was built for (about double the plausible length)."""

import unittest

from app.services.realtime_input_gate import TurnAudioStats, validate_turn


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


if __name__ == "__main__":
    unittest.main()
