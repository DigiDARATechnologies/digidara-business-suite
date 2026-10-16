"""Google Cloud TTS option: opt-in selection, request shape, WAV stripping, session behaviour."""
import asyncio
import os
import struct
import unittest
from unittest.mock import AsyncMock, patch

from app.services import google_tts_service as g


def _wav(samples: bytes) -> bytes:
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 7, 1, 8000, 8000, 1, 8)
    data = b"data" + struct.pack("<I", len(samples)) + samples
    body = b"WAVE" + fmt + data
    return b"RIFF" + struct.pack("<I", len(body)) + body


class SelectionTests(unittest.TestCase):
    def test_off_unless_explicitly_chosen(self):
        for value in ("", "elevenlabs", "sarvam"):
            with patch.dict(os.environ, {"VOICE_TTS_PROVIDER": value, "TAMIL_TTS_PROVIDER": value}):
                self.assertFalse(g.google_tts_enabled())
        with patch.dict(os.environ, {"VOICE_TTS_PROVIDER": "google"}):
            self.assertTrue(g.google_tts_enabled())

    def test_elevenlabs_setting_keeps_realtime_on_elevenlabs(self):
        from app.api import openai_realtime as rt
        with patch.dict(os.environ, {"VOICE_TTS_PROVIDER": "elevenlabs", "TAMIL_TTS_PROVIDER": "elevenlabs"}):
            self.assertEqual("elevenlabs", rt.external_tts_provider_name())
            self.assertEqual("elevenlabs", rt.resolve_runtime_metadata("tamil", "m", "t", "v")["tts_provider"])
        with patch.dict(os.environ, {"VOICE_TTS_PROVIDER": "google"}):
            self.assertEqual("google", rt.external_tts_provider_name())
            self.assertTrue(rt.external_voice_tts_enabled())
            self.assertEqual(["text"], rt.response_output_modalities("tamil"))


class RequestTests(unittest.TestCase):
    def test_tamil_default_voice_and_mulaw_8k(self):
        with patch.dict(os.environ, {"GOOGLE_TTS_TAMIL_VOICE": "", "GOOGLE_TTS_SPEAKING_RATE": ""}):
            body = g.build_request("வணக்கம்", "tamil")
        self.assertEqual({"languageCode": "ta-IN", "name": "ta-IN-Chirp3-HD-Kore"}, body["voice"])
        self.assertEqual({"audioEncoding": "MULAW", "sampleRateHertz": 8000}, body["audioConfig"])

    def test_english_voice_and_rate_override(self):
        with patch.dict(os.environ, {"GOOGLE_TTS_ENGLISH_VOICE": "en-IN-Chirp3-HD-Charon", "GOOGLE_TTS_SPEAKING_RATE": "5"}):
            body = g.build_request("Hello", "english")
        self.assertEqual("en-IN", body["voice"]["languageCode"])
        self.assertEqual(2.0, body["audioConfig"]["speakingRate"])

    def test_wav_header_is_stripped(self):
        self.assertEqual(b"\x7f" * 10, g.strip_wav_header(_wav(b"\x7f" * 10)))
        self.assertEqual(b"raw", g.strip_wav_header(b"raw"))


class SessionTests(unittest.TestCase):
    def _run(self, coro):
        return asyncio.run(coro)

    def test_speaks_in_100ms_frames(self):
        chunks = []

        async def on_chunk(b):
            chunks.append(b)

        async def go():
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "k"}), \
                    patch.object(g, "synthesize_mulaw", AsyncMock(return_value=b"\x01" * 2000)):
                s = g.GoogleSpeechSession(on_chunk, lambda: True)
                await s.start()
                await s.speak("வணக்கம்.")
                await s.finish()
        self._run(go())
        self.assertEqual([800, 800, 400], [len(c) for c in chunks])

    def test_barge_in_stops_mid_sentence(self):
        chunks = []
        state = {"go": True}

        async def on_chunk(b):
            chunks.append(b)
            state["go"] = False

        async def go():
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "k"}), \
                    patch.object(g, "synthesize_mulaw", AsyncMock(return_value=b"\x01" * 4000)):
                s = g.GoogleSpeechSession(on_chunk, lambda: state["go"])
                await s.start()
                await s.speak("long sentence")
        self._run(go())
        self.assertEqual(1, len(chunks))

    def test_missing_key_fails_loudly_so_backup_voice_takes_over(self):
        async def go():
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": ""}):
                await g.GoogleSpeechSession(AsyncMock(), lambda: True).start()
        with self.assertRaises(g.GoogleTTSError):
            self._run(go())


if __name__ == "__main__":
    unittest.main()
