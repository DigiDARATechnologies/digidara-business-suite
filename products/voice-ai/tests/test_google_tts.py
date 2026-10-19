"""Google Cloud TTS option: opt-in selection, request shape, WAV stripping, session behaviour."""
import asyncio
import ast
import os
import struct
import textwrap
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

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


class FakeStream:
    def __init__(self, packets=(), error=None):
        self.packets = iter(packets)
        self.error = error
        self.cancelled = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return SimpleNamespace(audio_content=next(self.packets))
        except StopIteration:
            if self.error:
                raise self.error
            raise StopAsyncIteration

    def cancel(self):
        self.cancelled = True


def fake_client(stream):
    return SimpleNamespace(
        streaming_synthesize=AsyncMock(return_value=stream),
        transport=SimpleNamespace(close=AsyncMock()),
    )


class SessionTests(unittest.TestCase):
    def _run(self, coro):
        return asyncio.run(coro)

    def test_speaks_in_100ms_frames(self):
        chunks = []

        async def on_chunk(b):
            chunks.append(b)

        async def go():
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "k"}), \
                    patch.object(g, "_streaming_client", return_value=fake_client(FakeStream([b"\x01" * 2000]))):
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
                    patch.object(g, "_streaming_client", return_value=fake_client(FakeStream([b"\x01" * 4000]))):
                s = g.GoogleSpeechSession(on_chunk, lambda: state["go"])
                await s.start()
                await s.speak("long sentence")
        self._run(go())
        self.assertEqual(1, len(chunks))

    def test_streaming_protocol_preserves_voice_rate_and_phone_audio(self):
        async def go():
            from google.cloud import texttospeech_v1 as tts
            with patch.dict(os.environ, {"GOOGLE_TTS_ENGLISH_VOICE": "en-IN-Chirp3-HD-Charon", "GOOGLE_TTS_SPEAKING_RATE": "1.1"}):
                requests = [r async for r in g._streaming_requests("Hello", "english")]
            self.assertEqual(2, len(requests))
            self.assertFalse(requests[0].input.text)
            config = requests[0].streaming_config
            self.assertEqual("en-IN-Chirp3-HD-Charon", config.voice.name)
            self.assertEqual("en-IN", config.voice.language_code)
            self.assertEqual(tts.AudioEncoding.MULAW, config.streaming_audio_config.audio_encoding)
            self.assertEqual(8000, config.streaming_audio_config.sample_rate_hertz)
            self.assertAlmostEqual(1.1, config.streaming_audio_config.speaking_rate)
            self.assertEqual("Hello", requests[1].input.text)
            self.assertFalse(requests[1].streaming_config.voice.name)
        self._run(go())

    def test_audio_is_forwarded_before_stream_finishes(self):
        async def go():
            first = asyncio.Event()
            release = asyncio.Event()

            class GatedStream(FakeStream):
                async def __anext__(self):
                    if first.is_set():
                        await release.wait()
                    return await super().__anext__()

            stream = GatedStream([b"first", b"second"])
            chunks = []

            async def on_chunk(chunk):
                chunks.append(chunk)
                first.set()

            client = fake_client(stream)
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "k"}), patch.object(g, "_streaming_client", return_value=client):
                session = g.GoogleSpeechSession(on_chunk, lambda: True)
                task = asyncio.create_task(session.speak("Hello"))
                await asyncio.wait_for(first.wait(), 1)
                self.assertEqual([b"first"], chunks)
                self.assertFalse(task.done())
                release.set()
                await asyncio.wait_for(task, 1)
                await session.finish()
            self.assertEqual([b"first", b"second"], chunks)
            self.assertTrue(stream.cancelled)
            self.assertIsNone(client.streaming_synthesize.call_args.kwargs["retry"])
            self.assertEqual(10.0, client.streaming_synthesize.call_args.kwargs["timeout"])
            client.transport.close.assert_awaited_once()
        self._run(go())

    def test_stop_cancels_waiting_stream_and_closes_channel(self):
        async def go():
            waiting = asyncio.Event()

            class WaitingStream(FakeStream):
                async def __anext__(self):
                    waiting.set()
                    await asyncio.Future()

            stream = WaitingStream()
            client = fake_client(stream)
            on_chunk = AsyncMock()
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "k"}), patch.object(g, "_streaming_client", return_value=client):
                session = g.GoogleSpeechSession(on_chunk, lambda: True)
                task = asyncio.create_task(session.speak("Hello"))
                await asyncio.wait_for(waiting.wait(), 1)
                await asyncio.wait_for(session.stop(), 1)
                await task
                await session.stop()
                await session.speak("Must not play")
            self.assertTrue(stream.cancelled)
            self.assertTrue(session.closed_or_stale)
            on_chunk.assert_not_awaited()
            client.transport.close.assert_awaited_once()
        self._run(go())

    def test_reuses_channel_across_sentences(self):
        async def go():
            client = fake_client(None)
            client.streaming_synthesize.side_effect = [FakeStream([b"one"]), FakeStream([b"two"])]
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "k"}), patch.object(g, "_streaming_client", return_value=client) as factory:
                session = g.GoogleSpeechSession(AsyncMock(), lambda: True)
                await session.start()
                await session.speak("One")
                await session.speak("Two")
                await session.finish()
            factory.assert_called_once()
            self.assertEqual(2, client.streaming_synthesize.await_count)
            client.transport.close.assert_awaited_once()
        self._run(go())

    def test_failures_distinguish_partial_audio_and_hide_provider_details(self):
        async def go():
            for packets in ([], [b"played"]):
                stream = FakeStream(packets, RuntimeError("sensitive-key-and-text"))
                with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "k"}), patch.object(g, "_streaming_client", return_value=fake_client(stream)):
                    session = g.GoogleSpeechSession(AsyncMock(), lambda: True)
                    with self.assertRaises(g.GoogleTTSError) as caught:
                        await session.speak("Hello")
                    self.assertEqual(bool(packets), caught.exception.audio_started)
                    self.assertNotIn("sensitive", str(caught.exception))
                    self.assertTrue(stream.cancelled)
                    await session.finish()
        self._run(go())

    def test_empty_audio_is_failure_before_playback(self):
        async def go():
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "k"}), patch.object(g, "_streaming_client", return_value=fake_client(FakeStream([b""]))):
                session = g.GoogleSpeechSession(AsyncMock(), lambda: True)
                with self.assertRaises(g.GoogleTTSError) as caught:
                    await session.speak("Hello")
                self.assertFalse(caught.exception.audio_started)
                await session.finish()
        self._run(go())

    def test_sdk_accepts_existing_api_key_without_adc(self):
        async def go():
            # Constructor/channel close only: no request or paid synthesis.
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "offline-test"}), patch("google.auth.default", side_effect=AssertionError("ADC must not be needed")):
                client = g._streaming_client()
                await client.transport.close()
        self._run(go())

    def test_missing_key_fails_loudly_so_backup_voice_takes_over(self):
        async def go():
            with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": ""}):
                await g.GoogleSpeechSession(AsyncMock(), lambda: True).start()
        with self.assertRaises(g.GoogleTTSError):
            self._run(go())


class WorkerRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_partial_audio_never_replays_on_first_or_retry_attempt(self):
        # Execute the production nested worker in a small closure harness so
        # both retry sites are exercised without opening a telephony socket.
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        node = next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "sarvam_tts_worker")
        worker_source = textwrap.dedent(ast.get_source_segment(source, node))
        for fail_first, partial in ((True, True), (False, True), (False, False)):
            with self.subTest(fail_first=fail_first, partial=partial):
                first = SimpleNamespace(speak=AsyncMock(side_effect=g.GoogleTTSError("first", audio_started=fail_first)), stop=AsyncMock())
                retry = SimpleNamespace(speak=AsyncMock(side_effect=g.GoogleTTSError("retry", audio_started=partial)), stop=AsyncMock())
                item = SimpleNamespace(kind="speak", enqueued_at=0, response_id="r", timing_item_id="t", playback_item_id="p", text="Hello")
                queue = SimpleNamespace(get=AsyncMock(side_effect=[item, asyncio.CancelledError()]), qsize=lambda: 0)
                timing = {}
                backup = AsyncMock(return_value=True)
                acquire = AsyncMock(side_effect=[first, retry])

                async def acquire_session(*args):
                    session = await acquire(*args)
                    state["set_session"](session)
                    return session

                env = {
                    "asyncio": asyncio, "GoogleTTSError": g.GoogleTTSError,
                    "time": SimpleNamespace(monotonic=lambda: 0),
                    "sarvam_speak_queue": queue, "interrupted_response_ids": set(),
                    "fallback_tts": SimpleNamespace(primary_recently_failed=lambda: False, note_primary_failure=lambda: None),
                    "speak_with_backup_voice": backup,
                    "acquire_sarvam_session": acquire_session,
                    "timing_for": lambda key: timing.setdefault(key, {}),
                    "external_tts_provider_name": lambda: "google",
                    "tts_spoken_text": {}, "SARVAM_RECONNECT_BACKOFF_SECONDS": 0,
                }
                factory = (
                    "def build():\n"
                    "    sarvam_session = None\n"
                    "    sarvam_session_response_id = None\n"
                    "    tts_finalizes_pending = 0\n"
                    "    tts_characters = 0\n"
                    "    def set_session(value):\n"
                    "        nonlocal sarvam_session\n"
                    "        sarvam_session = value\n"
                    + textwrap.indent(worker_source, "    ")
                    + "\n    return {'worker': sarvam_tts_worker, 'set_session': set_session}\n"
                )
                exec(compile(factory, "<google-streaming-worker-test>", "exec"), env)
                state = env["build"]()
                with self.assertRaises(asyncio.CancelledError):
                    await state["worker"]()
                self.assertEqual(1 if fail_first else 2, acquire.await_count)
                if fail_first or partial:
                    backup.assert_not_awaited()
                    self.assertEqual("partial_audio_error", timing["t"]["tts_failure"]["final_status"])
                    (first if fail_first else retry).stop.assert_awaited_once()
                else:
                    backup.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
