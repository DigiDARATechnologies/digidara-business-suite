"""BUG-019 follow-up: the language-menu clip could never be rendered.

text_to_speech_elevenlabs sent `Accept: audio/wav`, which ElevenLabs ignores --
the format is chosen by the `output_format` query parameter and defaults to MP3,
so normalize_language_prompt_wav() failed with "file does not start with RIFF id"
(seen on the test server). text_to_speech_elevenlabs_wav asks for raw PCM and
wraps it in a WAV header.
"""

import io
import unittest
import wave
from unittest.mock import MagicMock, patch

from app.services import elevenlabs_service as el
from app.services.language_prompt_audio import normalize_language_prompt_wav


def _response(status=200, content=b"\x01\x00" * 1600):
    r = MagicMock()
    r.status_code = status
    r.content = content
    r.text = "error"
    return r


class WavRequestTests(unittest.TestCase):
    def setUp(self):
        # female_voice_id would ask ElevenLabs for the voice's gender; keep tests offline.
        for target, value in (("_is_configured", True), ("_voice_id_for", "voice-ta"),
                              ("female_voice_id", "voice-ta")):
            p = patch.object(el, target, return_value=value)
            p.start()
            self.addCleanup(p.stop)
        self.client = MagicMock()
        p = patch.object(el, "_get_sync_client", return_value=self.client)
        p.start()
        self.addCleanup(p.stop)

    def test_asks_for_pcm_via_output_format_and_returns_a_real_wav(self):
        self.client.post.return_value = _response()
        data = el.text_to_speech_elevenlabs_wav("hello", language="tamil")
        self.assertEqual({"output_format": "pcm_16000"}, self.client.post.call_args.kwargs["params"])
        self.assertTrue(data.startswith(b"RIFF"))
        with wave.open(io.BytesIO(data)) as w:
            self.assertEqual((1, 2, 16000, 1600), (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()))

    def test_the_result_passes_the_clip_normaliser(self):
        self.client.post.return_value = _response(content=b"\x10\x00\xf0\xff" * 4000)
        self.assertTrue(normalize_language_prompt_wav(el.text_to_speech_elevenlabs_wav("x", language="tamil")).startswith(b"RIFF"))

    def test_an_odd_byte_count_is_trimmed(self):
        self.client.post.return_value = _response(content=b"\x01\x00\x02")
        with wave.open(io.BytesIO(el.text_to_speech_elevenlabs_wav("x"))) as w:
            self.assertEqual(1, w.getnframes())

    def test_errors_raise(self):
        for resp in (_response(status=401), _response(content=b"")):
            with self.subTest(status=resp.status_code):
                self.client.post.return_value = resp
                with self.assertRaises(RuntimeError):
                    el.text_to_speech_elevenlabs_wav("x")

    def test_not_configured_raises_without_calling_out(self):
        with patch.object(el, "_is_configured", return_value=False):
            with self.assertRaises(RuntimeError):
                el.text_to_speech_elevenlabs_wav("x")
        self.client.post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
