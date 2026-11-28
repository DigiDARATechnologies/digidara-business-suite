"""Tests for the ElevenLabs streaming TTS bridge -- a second Tamil TTS
provider tested alongside Sarvam (see the module's own docstring for why).

Uses a fake websocket (no real network) that mimics ElevenLabs' documented
protocol closely enough to exercise ElevenLabsSpeechSession's real bridging
logic: JSON messages over the socket, audio delivered as base64 chunks,
and no explicit per-sentence completion event (unlike Sarvam) -- which is
exactly what the idle-completion heuristic under test has to work around.
"""

import asyncio
import base64
import json
import os
import unittest
from unittest.mock import patch

import websockets

from app.services.elevenlabs_tts_service import (
    DEFAULT_ENGLISH_VOICE_ID,
    DEFAULT_MODEL_ID,
    ElevenLabsSpeechSession,
    ElevenLabsStreamingError,
    elevenlabs_tts_enabled,
    resolve_elevenlabs_model,
    resolve_elevenlabs_voice_id,
)


class _FakeElevenLabsWebsocket:
    """Mimics enough of websockets.WebSocketClientProtocol to exercise the
    real send/receive loop: send() records outgoing JSON, and incoming
    messages are delivered strictly in the order queued, via async
    iteration -- matching how the real socket delivers audio chunks."""

    def __init__(self):
        self.sent: list[dict] = []
        self.closed = False
        self._incoming: "asyncio.Queue[str | None]" = asyncio.Queue()

    def queue_audio(self, raw: bytes) -> None:
        self._incoming.put_nowait(json.dumps({
            "audio": base64.b64encode(raw).decode("ascii"),
        }))

    def queue_final(self) -> None:
        self._incoming.put_nowait(json.dumps({"isFinal": True}))

    async def send(self, data: str) -> None:
        if self.closed:
            raise websockets.exceptions.ConnectionClosed(None, None)
        self.sent.append(json.loads(data))

    async def close(self) -> None:
        self.closed = True
        self._incoming.put_nowait(None)

    def __aiter__(self):
        return self

    async def __anext__(self):
        item = await self._incoming.get()
        if item is None:
            raise websockets.exceptions.ConnectionClosed(None, None)
        return item


def _fake_connect(fake_ws: _FakeElevenLabsWebsocket):
    async def connect(url, additional_headers=None):
        return fake_ws
    return connect


class ConfigResolutionTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(elevenlabs_tts_enabled())

    def test_enabled_only_for_the_exact_opt_in_value(self):
        with patch.dict(os.environ, {"TAMIL_TTS_PROVIDER": "elevenlabs"}, clear=True):
            self.assertTrue(elevenlabs_tts_enabled())
        with patch.dict(os.environ, {"TAMIL_TTS_PROVIDER": "sarvam"}, clear=True):
            self.assertFalse(elevenlabs_tts_enabled())

    def test_voice_id_and_model_read_from_env(self):
        with patch.dict(os.environ, {"ELEVENLABS_TAMIL_VOICE_ID": "abc123"}, clear=True):
            self.assertEqual("abc123", resolve_elevenlabs_voice_id())
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual("", resolve_elevenlabs_voice_id())
            self.assertEqual(DEFAULT_ENGLISH_VOICE_ID, resolve_elevenlabs_voice_id("english"))
            self.assertEqual(DEFAULT_MODEL_ID, resolve_elevenlabs_model())
        with patch.dict(os.environ, {"ELEVENLABS_MODEL_ID": "eleven_turbo_v2_5"}, clear=True):
            self.assertEqual("eleven_turbo_v2_5", resolve_elevenlabs_model())


class ElevenLabsSpeechSessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # The female-voice check asks ElevenLabs for the voice's gender; keep
        # these tests offline (tests/test_female_voice.py covers the check).
        p = patch("app.services.elevenlabs_voices.female_voice_id", side_effect=lambda v, *_: v)
        p.start()
        self.addCleanup(p.stop)

    async def test_raises_when_api_key_missing(self):
        with patch.dict(os.environ, {"ELEVENLABS_TAMIL_VOICE_ID": "abc"}, clear=True):
            session = ElevenLabsSpeechSession(on_chunk=lambda _b: None, should_continue=lambda: True)
            with self.assertRaises(ElevenLabsStreamingError):
                await session.start()

    async def test_raises_when_voice_id_missing(self):
        with patch.dict(os.environ, {"ELEVENLABS_API_KEY": "sk-test"}, clear=True):
            session = ElevenLabsSpeechSession(on_chunk=lambda _b: None, should_continue=lambda: True)
            with self.assertRaises(ElevenLabsStreamingError):
                await session.start()

    async def test_start_sends_the_required_leading_space_message(self):
        fake_ws = _FakeElevenLabsWebsocket()
        env = {"ELEVENLABS_API_KEY": "sk-test", "ELEVENLABS_TAMIL_VOICE_ID": "abc"}
        with patch.dict(os.environ, env, clear=True):
            with patch("app.services.elevenlabs_tts_service.websockets.connect", _fake_connect(fake_ws)):
                session = ElevenLabsSpeechSession(on_chunk=lambda _b: None, should_continue=lambda: True)
                await session.start()
                await session.stop()
        # ElevenLabs' own documented protocol requires the FIRST message's
        # text to be exactly a single space.
        self.assertEqual(" ", fake_ws.sent[0]["text"])

    async def test_idle_session_sends_documented_space_keepalive_before_next_sentence(self):
        fake_ws = _FakeElevenLabsWebsocket()
        received: list[bytes] = []

        async def on_chunk(raw: bytes) -> None:
            received.append(raw)

        env = {"ELEVENLABS_API_KEY": "sk-test", "ELEVENLABS_TAMIL_VOICE_ID": "abc"}
        with patch.dict(os.environ, env, clear=True):
            with patch("app.services.elevenlabs_tts_service.websockets.connect", _fake_connect(fake_ws)):
                with patch("app.services.elevenlabs_tts_service.KEEPALIVE_INTERVAL_SECONDS", 0.01):
                    with patch("app.services.elevenlabs_tts_service.IDLE_COMPLETION_SECONDS", 0.02):
                        session = ElevenLabsSpeechSession(on_chunk=on_chunk, should_continue=lambda: True)
                        await session.start()
                        await asyncio.sleep(0.03)
                        fake_ws.queue_audio(b"second")
                        await session.speak("Second sentence.")
                        await session.stop()

        self.assertGreaterEqual(sum(1 for message in fake_ws.sent if message.get("text") == " "), 2)
        self.assertIn("Second sentence. ", [message.get("text") for message in fake_ws.sent])
        self.assertEqual([b"second"], received)

    async def test_speaks_a_sentence_and_forwards_audio_chunks_in_order(self):
        fake_ws = _FakeElevenLabsWebsocket()
        received: list[bytes] = []

        async def on_chunk(raw: bytes) -> None:
            received.append(raw)

        env = {"ELEVENLABS_API_KEY": "sk-test", "ELEVENLABS_TAMIL_VOICE_ID": "abc"}
        with patch.dict(os.environ, env, clear=True):
            with patch("app.services.elevenlabs_tts_service.websockets.connect", _fake_connect(fake_ws)):
                with patch("app.services.elevenlabs_tts_service.IDLE_COMPLETION_SECONDS", 0.02):
                    session = ElevenLabsSpeechSession(on_chunk=on_chunk, should_continue=lambda: True)
                    await session.start()
                    fake_ws.queue_audio(b"chunk-a")
                    fake_ws.queue_audio(b"chunk-b")
                    await session.speak("First sentence.")
                    await session.stop()

        self.assertEqual([b"chunk-a", b"chunk-b"], received)
        self.assertEqual("First sentence. ", fake_ws.sent[1]["text"])
        self.assertTrue(fake_ws.sent[1]["flush"])

    async def test_raises_when_connection_dies_before_any_audio_for_the_sentence(self):
        """Regression-shaped test mirroring the real Sarvam incident this
        session fixed earlier: convert()/flush() (here: send()) succeeding
        doesn't guarantee any audio actually arrives. Confirming that a
        connection closing with zero chunks delivered for the just-sent
        sentence raises, so the caller's existing retry logic (built for
        Sarvam, reused unchanged for whichever provider is active) can
        catch it."""
        fake_ws = _FakeElevenLabsWebsocket()
        env = {"ELEVENLABS_API_KEY": "sk-test", "ELEVENLABS_TAMIL_VOICE_ID": "abc"}
        with patch.dict(os.environ, env, clear=True):
            with patch("app.services.elevenlabs_tts_service.websockets.connect", _fake_connect(fake_ws)):
                with patch("app.services.elevenlabs_tts_service.IDLE_COMPLETION_SECONDS", 0.02):
                    session = ElevenLabsSpeechSession(on_chunk=lambda _b: None, should_continue=lambda: True)
                    await session.start()
                    # Simulate the server closing the socket right after
                    # accepting the sentence, before any audio is sent.
                    await fake_ws.close()
                    with self.assertRaises(ElevenLabsStreamingError):
                        await session.speak("This never gets any audio.")

    async def test_stop_closes_the_connection_even_mid_sentence(self):
        fake_ws = _FakeElevenLabsWebsocket()
        continue_flag = {"value": True}
        env = {"ELEVENLABS_API_KEY": "sk-test", "ELEVENLABS_TAMIL_VOICE_ID": "abc"}
        with patch.dict(os.environ, env, clear=True):
            with patch("app.services.elevenlabs_tts_service.websockets.connect", _fake_connect(fake_ws)):
                session = ElevenLabsSpeechSession(
                    on_chunk=lambda _b: None, should_continue=lambda: continue_flag["value"],
                )
                await session.start()
                continue_flag["value"] = False
                await session.stop()
        self.assertTrue(fake_ws.closed)

    async def test_finish_sends_empty_text_and_closes_without_waiting_forever(self):
        """Regression for a real bug caught by this same test suite: finish()
        originally waited indefinitely (up to _drain()'s own timeout) for
        the server to close the connection after the end-of-stream signal --
        unconfirmed behavior that isn't part of ElevenLabs' documented
        protocol. This fake never closes on its own, so if finish() were
        still waiting on that assumption, this test would take
        FINISH_GRACE_SECONDS + _drain()'s timeout instead of closing the
        connection itself well within the patched grace period."""
        fake_ws = _FakeElevenLabsWebsocket()
        env = {"ELEVENLABS_API_KEY": "sk-test", "ELEVENLABS_TAMIL_VOICE_ID": "abc"}
        with patch.dict(os.environ, env, clear=True):
            with patch("app.services.elevenlabs_tts_service.websockets.connect", _fake_connect(fake_ws)):
                with patch("app.services.elevenlabs_tts_service.FINISH_GRACE_SECONDS", 0.02):
                    session = ElevenLabsSpeechSession(on_chunk=lambda _b: None, should_continue=lambda: True)
                    await session.start()
                    await session.finish()
        self.assertEqual("", fake_ws.sent[-1]["text"])
        self.assertTrue(fake_ws.closed)


if __name__ == "__main__":
    unittest.main()
