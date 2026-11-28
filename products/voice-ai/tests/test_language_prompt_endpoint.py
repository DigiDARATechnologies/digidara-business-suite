"""BUG-019 (Voice AI Bugs, Medium): the public language-prompt endpoint synthesized paid TTS.

GET /api/plivo/language-prompt-v2.wav is public (Plivo fetches it). When the clip
file was missing it rendered a paid ElevenLabs clip for ANY anonymous request --
once per container on every deploy (the Dockerfile never copied static/ and *.wav
is gitignored) and again on every request while ElevenLabs was failing. Now the
clip is served if present; synthesis needs the signed URL we hand Plivo, runs one
at a time, backs off after a failure, and the endpoint is rate limited.
"""

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.api import plivo
from app.api.request_limits import LIMITER
from app.main import app

ENV = {"PLIVO_STREAM_TOKEN_SECRET": "test-secret-0123456789abcdef", "WEBHOOK_BASE_URL": "https://voice.test"}


class PromptEndpointTests(unittest.TestCase):
    def setUp(self):
        LIMITER.reset()
        self.addCleanup(LIMITER.reset)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, {**ENV, "LANGUAGE_PROMPT_DIR": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        plivo._prompt_failed_at = None
        self.addCleanup(setattr, plivo, "_prompt_failed_at", None)
        self.client = TestClient(app, raise_server_exceptions=False)
        self.clip = Path(self.tmp.name) / "language_prompt_v4.wav"
        self.url = "/api/plivo/language-prompt-v2.wav"
        self.render = patch("app.services.elevenlabs_service.text_to_speech_elevenlabs_wav", return_value=b"raw-audio")
        self.normalize = patch.object(plivo, "normalize_language_prompt_wav", side_effect=lambda audio: b"RIFF-clip:" + audio)

    def test_an_anonymous_request_never_triggers_a_paid_render(self):
        with self.render as tts, self.normalize:
            for _ in range(5):
                self.assertEqual(404, self.client.get(self.url).status_code)
                self.assertEqual(404, self.client.get(self.url, params={"t": "guess"}).status_code)
        tts.assert_not_called()
        self.assertFalse(self.clip.exists())

    def test_the_signed_url_renders_once_then_everyone_gets_the_cached_clip(self):
        with self.render as tts, self.normalize:
            signed = self.client.get(self.url, params={"t": plivo.language_prompt_token()})
            self.assertEqual(200, signed.status_code)
            self.assertEqual("audio/wav", signed.headers["content-type"])
            self.assertEqual(b"RIFF-clip:raw-audio", signed.content)
            anonymous = self.client.get(self.url)
            self.assertEqual(200, anonymous.status_code, "an existing clip is served without a token")
            self.assertEqual(b"RIFF-clip:raw-audio", anonymous.content)
        self.assertEqual(1, tts.call_count)

    def test_a_shipped_clip_is_served_and_never_re_rendered(self):
        self.clip.write_bytes(b"RIFF-shipped")
        with self.render as tts:
            response = self.client.get(self.url, params={"t": plivo.language_prompt_token()})
        self.assertEqual(b"RIFF-shipped", response.content)
        tts.assert_not_called()

    def test_the_mp3_alias_behaves_identically(self):
        with self.render as tts, self.normalize:
            self.assertEqual(404, self.client.get("/api/plivo/language-prompt.mp3").status_code)
        tts.assert_not_called()

    def test_a_failing_provider_is_tried_once_then_left_alone_for_the_cooldown(self):
        token = {"t": plivo.language_prompt_token()}
        failing = patch("app.services.elevenlabs_service.text_to_speech_elevenlabs_wav", side_effect=RuntimeError("elevenlabs 429"))
        with failing as tts, self.normalize:
            codes = [self.client.get(self.url, params=token).status_code for _ in range(6)]
        self.assertEqual([503] * 6, codes)
        self.assertEqual(1, tts.call_count, "one failed paid attempt, then a cooldown -- not one per request")
        self.assertFalse(self.clip.exists())

    def test_synthesis_is_retried_after_the_cooldown(self):
        token = {"t": plivo.language_prompt_token()}
        with patch("app.services.elevenlabs_service.text_to_speech_elevenlabs_wav", side_effect=RuntimeError("down")), self.normalize:
            self.assertEqual(503, self.client.get(self.url, params=token).status_code)
        plivo._prompt_failed_at = time.monotonic() - plivo._PROMPT_FAILURE_COOLDOWN_SECONDS - 1
        with self.render as tts, self.normalize:
            self.assertEqual(200, self.client.get(self.url, params=token).status_code)
        self.assertEqual(1, tts.call_count)

    def test_concurrent_first_requests_share_one_render(self):
        calls = []

        def slow_render(*args, **kwargs):
            calls.append(1)
            time.sleep(0.15)
            return b"raw-audio"

        results = []
        with patch("app.services.elevenlabs_service.text_to_speech_elevenlabs_wav", side_effect=slow_render), self.normalize:
            threads = [threading.Thread(target=lambda: results.append(plivo._ensure_language_prompt_audio(True))) for _ in range(6)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(1, len(calls), "six simultaneous callers, one paid render")
        self.assertEqual(6, len(results))

    def test_no_secret_means_no_token_and_no_anonymous_synthesis(self):
        with patch.dict(os.environ, {"PLIVO_STREAM_TOKEN_SECRET": "", "PLIVO_AUTH_TOKEN": "", "JWT_SECRET": ""}):
            self.assertEqual("", plivo.language_prompt_token())
            self.assertFalse(plivo._valid_language_prompt_token(""))
            with self.render as tts:
                self.assertEqual(404, self.client.get(self.url).status_code)
            tts.assert_not_called()

    def test_the_endpoint_is_rate_limited(self):
        self.clip.write_bytes(b"RIFF-shipped")
        codes = [self.client.get(self.url).status_code for _ in range(62)]
        self.assertEqual(200, codes[0])
        self.assertEqual(429, codes[-1])

    def test_a_partially_written_clip_is_never_served(self):
        # rendering writes a temp file and renames it: the final path only ever holds a complete clip
        token = {"t": plivo.language_prompt_token()}
        with self.render, self.normalize:
            self.client.get(self.url, params=token)
        self.assertFalse((Path(self.tmp.name) / "language_prompt_v4.tmp").exists())
        self.assertTrue(self.clip.exists())


class AnswerXmlCarriesTheSignedUrlTests(unittest.IsolatedAsyncioTestCase):
    async def test_the_play_url_given_to_plivo_includes_the_token(self):
        request = MagicMock()
        request.base_url = "https://voice.test/"
        request.headers = {}
        with patch.dict(os.environ, {**ENV, "SKIP_LANGUAGE_PROMPT": ""}), \
             patch.object(plivo, "_signed_form", return_value={"CallUUID": "c1"}), \
             patch.object(plivo, "_bind", return_value={"provider_call_id": "c1"}), \
             patch.object(plivo.call_log_service, "update_call_log_status"):
            expected_url = "https://voice.test/api/plivo/language-prompt-v2.wav?t=" + plivo.language_prompt_token()
            response = await plivo.answer(request, customer_id=1, campaign_id=2, correlation_id="corr-1", db=MagicMock())
        xml = response.body.decode("utf-8")
        self.assertIn(expected_url, xml)

    def test_the_token_is_stable_and_secret_dependent(self):
        with patch.dict(os.environ, ENV):
            first = plivo.language_prompt_token()
            self.assertEqual(first, plivo.language_prompt_token())
        with patch.dict(os.environ, {"PLIVO_STREAM_TOKEN_SECRET": "another-secret-0123456789abcd"}):
            self.assertNotEqual(first, plivo.language_prompt_token())


if __name__ == "__main__":
    unittest.main()
