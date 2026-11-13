"""Call 478 (13 Nov 2026): caller turns whose transcript never arrived were
never answered, leaving ~55s of silence at the end of the call."""

import inspect
import unittest

from app.api import openai_realtime


class MissingTranscriptRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.source = inspect.getsource(openai_realtime)

    def test_transcription_failure_is_logged_and_recovered(self):
        self.assertIn('"conversation.item.input_audio_transcription.failed"', self.source)
        self.assertIn('await recover_missing_transcript(failed_item_id, "failed")', self.source)

    def test_tamil_turns_have_a_watchdog(self):
        self.assertIn("watch_for_missing_transcript(input_item_id)", self.source)
        self.assertGreater(openai_realtime.MISSING_TRANSCRIPT_TIMEOUT_SECONDS, 1.5)
        self.assertLessEqual(openai_realtime.MISSING_TRANSCRIPT_TIMEOUT_SECONDS, 5)

    def test_recovery_skips_noise_and_finished_turns(self):
        start = self.source.index("async def recover_missing_transcript")
        body = self.source[start:self.source.index("async def watch_for_missing_transcript")]
        self.assertIn("item_id in processed_input_items", body)
        self.assertIn('call_lifecycle_state != "ACTIVE"', body)
        self.assertIn("stats.voiced_frames < turn_min_voiced_frames", body)
        self.assertIn("Do not end the call", body)
        self.assertNotIn("text", body.split("print(")[1].split(")")[0])


if __name__ == "__main__":
    unittest.main()
