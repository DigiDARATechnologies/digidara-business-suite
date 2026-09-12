import asyncio
import base64
import os
import queue
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services.sarvam_tts_service import (
    SarvamSpeechSession,
    SarvamStreamingError,
    extract_complete_sentences,
    resolve_sarvam_pace,
    resolve_sarvam_speaker,
    resolve_sarvam_temperature,
    sarvam_tts_enabled,
)


class _FakeWebsocket:
    """Just enough of websockets.sync.client's connection for close() to be
    observable in tests."""

    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class _FakeSocketClient:
    """Mimics sarvamai's TextToSpeechStreamingSocketClient closely enough to
    exercise SarvamSpeechSession's real bridging logic -- crucially,
    matching its actual threading model: convert()/flush() are sends that
    can happen from any thread (SarvamSpeechSession.speak() calls them via
    run_in_executor), but message DELIVERY (the on_message callback) only
    ever happens from within start_listening()'s own loop, on whichever
    thread is running it. A fake that invoked the callback directly from
    flush() would let a completion event's _Done exception propagate out of
    the wrong call stack entirely, silently making the real bug this class
    exists to avoid impossible to reproduce in a test."""

    def __init__(
        self, replies_per_convert: list[list[bytes]], send_completion_event: bool,
        die_after_convert: int | None = None,
    ):
        self._replies = list(replies_per_convert)
        self._send_completion_event = send_completion_event
        # Index (0-based) of the convert() call after which the connection
        # dies mid-generation, matching a real incident: Sarvam streamed
        # some real audio for a sentence, then closed the connection before
        # ever sending that sentence's completion event.
        self._die_after_convert = die_after_convert
        self.configured_with: dict | None = None
        self.converted_texts: list[str] = []
        self._callback = None
        self._websocket = _FakeWebsocket()
        self._pending: "queue.Queue[tuple[str, bytes | None]]" = queue.Queue()

    def on(self, _event_name, callback):
        self._callback = callback

    def configure(self, **kwargs):
        self.configured_with = kwargs

    def _send_model(self, data):
        # Production bypasses configure() to reach the temperature field
        # the SDK wrapper doesn't expose yet (see sarvam_tts_service.py) --
        # this records what was actually sent the same way configure()'s
        # fake did, so existing assertions on configured_with still work.
        self.configured_with = data.data.dict()

    def convert(self, text):
        self.converted_texts.append(text)

    def flush(self):
        index = len(self.converted_texts) - 1
        chunks = self._replies[index] if index < len(self._replies) else []
        for chunk in chunks:
            self._pending.put(("audio", chunk))
        if index == self._die_after_convert:
            self._pending.put(("die", None))
        elif self._send_completion_event:
            self._pending.put(("event", None))

    def start_listening(self):
        while not self._websocket.closed:
            try:
                kind, payload = self._pending.get(timeout=0.02)
            except queue.Empty:
                continue
            if kind == "audio":
                self._callback(SimpleNamespace(
                    type="audio",
                    data=SimpleNamespace(audio=base64.b64encode(payload).decode("ascii")),
                ))
            elif kind == "event":
                self._callback(SimpleNamespace(type="event", data=SimpleNamespace(event_type="final")))
            elif kind == "die":
                raise ConnectionError("simulated Sarvam server-side close mid-generation")


class _FakeConnectContext:
    """Mirrors sarvamai's real connect() context manager (confirmed in
    text_to_speech_streaming/raw_client.py): it wraps websockets' own sync
    client connect(), so exiting the `with` block in _worker() always closes
    the underlying websocket -- whether that exit is the ordinary end of the
    block or a caught _Done. A no-op __exit__ here left a real race in tests
    that asserted the connection ends up closed: it only passed when
    _completions_received had already caught up to _sentences_sent by the
    time finish() ran its own direct-close branch, and could flake on a
    slower/busier machine where that hadn't happened yet."""

    def __init__(self, socket_client: _FakeSocketClient):
        self._socket_client = socket_client

    def __enter__(self):
        return self._socket_client

    def __exit__(self, *exc_info):
        self._socket_client._websocket.close()
        return False


def _fake_client(
    replies_per_convert: list[list[bytes]], send_completion_event: bool = True,
    die_after_convert: int | None = None,
):
    socket_client = _FakeSocketClient(replies_per_convert, send_completion_event, die_after_convert)
    client = MagicMock()
    client.text_to_speech_streaming.connect.return_value = _FakeConnectContext(socket_client)
    return client, socket_client


class SarvamTtsConfigTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(sarvam_tts_enabled())

    def test_enabled_only_for_the_exact_opt_in_value(self):
        with patch.dict(os.environ, {"TAMIL_TTS_PROVIDER": "sarvam"}, clear=True):
            self.assertTrue(sarvam_tts_enabled())
        with patch.dict(os.environ, {"TAMIL_TTS_PROVIDER": "SARVAM"}, clear=True):
            self.assertTrue(sarvam_tts_enabled())
        with patch.dict(os.environ, {"TAMIL_TTS_PROVIDER": "openai"}, clear=True):
            self.assertFalse(sarvam_tts_enabled())

    def test_speaker_defaults_to_shreya(self):
        """shreya won a direct listening comparison against ishita/pooja/
        priya/kavya on DigiDARA's own real Tamil lines (2026-08-26)."""
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_sarvam_speaker(), "shreya")
        with patch.dict(os.environ, {"SARVAM_TAMIL_SPEAKER": "anushka"}, clear=True):
            self.assertEqual(resolve_sarvam_speaker(), "anushka")

    def test_pace_defaults_to_a_15_percent_speedup(self):
        """Requested after live testing found the reply-start latency itself
        hard to reduce further -- a faster pace doesn't touch that delay, it
        only shortens how long each reply takes once it starts, making the
        overall conversation feel less sluggish."""
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_sarvam_pace(), 1.15)

    def test_pace_is_bounded_to_the_real_api_range(self):
        with patch.dict(os.environ, {"SARVAM_TAMIL_PACE": "0.1"}, clear=True):
            self.assertEqual(resolve_sarvam_pace(), 0.5)
        with patch.dict(os.environ, {"SARVAM_TAMIL_PACE": "9.0"}, clear=True):
            self.assertEqual(resolve_sarvam_pace(), 2.0)
        with patch.dict(os.environ, {"SARVAM_TAMIL_PACE": "not-a-number"}, clear=True):
            self.assertEqual(resolve_sarvam_pace(), 1.15)

    def test_temperature_defaults_above_sarvams_own_flat_default(self):
        """Sarvam's own default (0.6) is unset until now, so every call so
        far used the flattest, least expressive setting available -- real
        feedback (2026-08-27) was that the voice still sounds like it's
        reading rather than speaking."""
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_sarvam_temperature(), 0.9)

    def test_temperature_is_bounded_to_the_real_api_range(self):
        """The real API rejects anything above 1.0 with 'Input should be
        less than or equal to 1' -- confirmed directly against the live API,
        since Sarvam's own docs wrongly claim the range goes up to 2.0."""
        with patch.dict(os.environ, {"SARVAM_TAMIL_TEMPERATURE": "5.0"}, clear=True):
            self.assertEqual(resolve_sarvam_temperature(), 1.0)
        with patch.dict(os.environ, {"SARVAM_TAMIL_TEMPERATURE": "-1.0"}, clear=True):
            self.assertEqual(resolve_sarvam_temperature(), 0.01)
        with patch.dict(os.environ, {"SARVAM_TAMIL_TEMPERATURE": "not-a-number"}, clear=True):
            self.assertEqual(resolve_sarvam_temperature(), 0.9)


class ExtractCompleteSentencesTests(unittest.TestCase):
    def test_splits_on_sentence_terminators(self):
        sentences, remainder = extract_complete_sentences("First sentence. Second one? Third!")
        self.assertEqual(["First sentence.", "Second one?", "Third!"], sentences)
        self.assertEqual("", remainder)

    def test_keeps_incomplete_trailing_text_buffered(self):
        sentences, remainder = extract_complete_sentences("Done sentence. Still typin")
        self.assertEqual(["Done sentence."], sentences)
        self.assertEqual(" Still typin", remainder)

    def test_no_terminator_yet_returns_everything_as_remainder(self):
        sentences, remainder = extract_complete_sentences("இப்ப பேச வசதியா")
        self.assertEqual([], sentences)
        self.assertEqual("இப்ப பேச வசதியா", remainder)


class SarvamSpeechSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_speaks_multiple_sentences_on_one_connection_in_order(self):
        """This is the actual point of SarvamSpeechSession over the old
        one-shot design: convert() is called once per sentence, on the same
        connection, as each becomes available -- not once with the whole
        reply after waiting for it to finish generating."""
        client, socket_client = _fake_client([[b"chunk-1a", b"chunk-1b"], [b"chunk-2a"]])
        received: list[bytes] = []

        async def on_chunk(raw: bytes) -> None:
            received.append(raw)

        with patch.dict(os.environ, {"SARVAM_API_KEY": "test-key"}, clear=True):
            with patch("app.services.sarvam_tts_service.SarvamAI", return_value=client):
                session = SarvamSpeechSession(on_chunk=on_chunk, should_continue=lambda: True)
                await session.start()
                await session.speak("First sentence.")
                await session.speak("Second sentence.")
                await session.finish()

        self.assertEqual(["First sentence.", "Second sentence."], socket_client.converted_texts)
        self.assertEqual([b"chunk-1a", b"chunk-1b", b"chunk-2a"], received)
        self.assertTrue(socket_client._websocket.closed)
        self.assertEqual(socket_client.configured_with["language_code"], "ta-IN")
        self.assertEqual(socket_client.configured_with["output_audio_codec"], "mulaw")
        self.assertEqual(socket_client.configured_with["temperature"], 0.9)

    async def test_speak_raises_when_the_connection_dies_mid_sentence(self):
        """Regression for a real incident: two live calls where Sarvam
        accepted the connection, streamed some real audio for a sentence,
        then closed it before ever sending that sentence's completion event
        -- confirmed by re-transcribing the real recordings, where those
        sentences played partway then went silent. convert()/flush() had
        already returned successfully (they only send, they don't confirm
        delivery), so nothing raised anywhere the caller could catch and
        retry -- the caller's own retry-on-failure logic (added right after
        the first incident) never even engaged. speak() must now wait for
        actual confirmation and raise if the connection dies first."""
        client, socket_client = _fake_client(
            [[b"partial-chunk"]], send_completion_event=True, die_after_convert=0,
        )
        received: list[bytes] = []

        async def on_chunk(raw: bytes) -> None:
            received.append(raw)

        with patch.dict(os.environ, {"SARVAM_API_KEY": "test-key"}, clear=True):
            with patch("app.services.sarvam_tts_service.SarvamAI", return_value=client):
                session = SarvamSpeechSession(on_chunk=on_chunk, should_continue=lambda: True)
                await session.start()
                with self.assertRaises(SarvamStreamingError):
                    await session.speak("This sentence gets cut off mid-way.")
                await session.stop()

        self.assertEqual([b"partial-chunk"], received)

    async def test_requests_a_completion_event_per_convert_call(self):
        """Regression for the real 408 timeout bug: Sarvam sends a
        completion event once PER convert() call, not once per connection
        (confirmed against the real API) -- so finish() must count sentences
        sent vs. completions received, not stop on the first one, or a
        multi-sentence reply would get cut off after its first sentence."""
        client, socket_client = _fake_client([[b"c1"], [b"c2"], [b"c3"]])
        received: list[bytes] = []

        async def on_chunk(raw: bytes) -> None:
            received.append(raw)

        with patch.dict(os.environ, {"SARVAM_API_KEY": "test-key"}, clear=True):
            with patch("app.services.sarvam_tts_service.SarvamAI", return_value=client):
                session = SarvamSpeechSession(on_chunk=on_chunk, should_continue=lambda: True)
                await session.start()
                await session.speak("One.")
                await session.speak("Two.")
                await session.speak("Three.")
                await session.finish()

        self.assertEqual([b"c1", b"c2", b"c3"], received)
        _args, kwargs = client.text_to_speech_streaming.connect.call_args
        self.assertEqual("true", kwargs.get("send_completion_event"))

    async def test_stop_ends_the_session_even_mid_sentence(self):
        """Barge-in path: stop() must close the connection immediately,
        regardless of how many sentences have been sent/completed."""
        client, socket_client = _fake_client([[b"c1"], [b"c2"]])
        received: list[bytes] = []

        async def on_chunk(raw: bytes) -> None:
            received.append(raw)

        continue_flag = {"value": True}

        with patch.dict(os.environ, {"SARVAM_API_KEY": "test-key"}, clear=True):
            with patch("app.services.sarvam_tts_service.SarvamAI", return_value=client):
                session = SarvamSpeechSession(
                    on_chunk=on_chunk, should_continue=lambda: continue_flag["value"],
                )
                await session.start()
                await session.speak("One.")
                continue_flag["value"] = False
                await session.stop()

        self.assertTrue(socket_client._websocket.closed)

    async def test_raises_when_api_key_missing(self):
        with patch.dict(os.environ, {}, clear=True):
            session = SarvamSpeechSession(on_chunk=lambda _b: None, should_continue=lambda: True)
            with self.assertRaises(SarvamStreamingError):
                await session.start()


if __name__ == "__main__":
    unittest.main()
