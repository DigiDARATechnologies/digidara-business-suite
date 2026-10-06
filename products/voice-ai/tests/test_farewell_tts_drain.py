"""ClickUp (Kiruthika, Ending of the call): on Tamil calls the goodbye was cut
off. response.done arrives when OpenAI finishes the text, but the external TTS
worker is still synthesising the later sentences, so the hangup timer only
covered the audio sent so far. The hangup must wait for the TTS queue."""

import inspect
import unittest

from app.api import openai_realtime


class FarewellWaitsForTtsQueueTests(unittest.TestCase):
    def setUp(self):
        self.source = inspect.getsource(openai_realtime)

    def test_hangup_waits_for_queued_tts_before_timing_playback(self):
        body = self.source[self.source.index("async def graceful_customer_hangup"):]
        body = body[: body.index("def schedule_graceful_customer_hangup")]
        wait = body.index("tts_queue_drained.wait()")
        self.assertLess(wait, body.index("sent_ms = response_audio_sent_bytes"))
        self.assertIn("FAREWELL_TTS_DRAIN_MAX_SECONDS", body)
        # A checkpoint for the first sentence must not end the call early.
        self.assertIn("closing_playback_complete.clear()", body)

    def test_each_queued_finalize_is_counted_and_released(self):
        self.assertIn("tts_finalizes_pending += 1", self.source)
        worker = self.source[self.source.index("async def sarvam_tts_worker"):]
        worker = worker[: worker.index("if item.response_id in interrupted_response_ids")]
        self.assertIn("finally:", worker)
        self.assertIn("tts_queue_drained.set()", worker)

    def test_drain_wait_is_bounded(self):
        self.assertLessEqual(openai_realtime.FAREWELL_TTS_DRAIN_MAX_SECONDS, 30)


class FarewellCannotBeInterruptedTests(unittest.TestCase):
    """Call 243: the caller said "சரி" over the goodbye and it stopped at
    "நன்றி. நல்ல…". The goodbye is now protected like the greeting."""

    def setUp(self):
        self.source = inspect.getsource(openai_realtime)

    def test_confirmed_barge_in_skips_the_farewell(self):
        body = self.source[self.source.index("async def confirm_barge_in"):]
        body = body[: body.index("barge_in_rms_frames.get(item_id")]
        self.assertIn("if farewell_is_playing():", body)

    def test_immediate_clear_skips_the_farewell(self):
        self.assertIn("if stream_sid and has_unplayed_audio and not farewell_is_playing():", self.source)


if __name__ == "__main__":
    unittest.main()
