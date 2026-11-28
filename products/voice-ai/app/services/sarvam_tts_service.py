"""Optional Sarvam AI streaming TTS bridge for Tamil calls.

Opt-in via TAMIL_TTS_PROVIDER=sarvam (default unset -- OpenAI's own Tamil
voice is used, completely unchanged, unless this is explicitly turned on).

Background: real teammate/customer feedback described DigiDARA's Tamil
voice as sounding synthetic/"Google Translate"-like next to a competitor's
bank voicebot. OpenAI's Realtime voices are generic multilingual personas,
not trained on native Indian speech; Sarvam's Bulbul v3 is trained from
scratch on Indian speech and was confirmed, by direct listening across
several candidate voices on DigiDARA's own real Tamil lines, to sound more
natural (settled on "shreya" after an ishita/pooja/priya/kavya/shreya
comparison).

Verified live against the real Sarvam API before this was wired in:
- Streaming latency: ~220-260ms first-byte (matches Sarvam's advertised
  sub-250ms claim).
- mulaw/8kHz output (matches Plivo's telephony format) works, despite the
  SDK's own configure() docstring claiming "currently supports MP3 only".
- Interruption cost: Sarvam has NO server-side cancel (their own docs say
  to close and reopen the connection) -- measured ~580-625ms of real
  silence between a barge-in and the next reply starting, versus OpenAI's
  own near-instant response.cancel on an already-open connection. Accepted
  tradeoff for voice quality; not yet confirmed acceptable on a live call.
- send_completion_event="true" makes Sarvam send an explicit {"type":
  "event"} message once a convert() call's audio is fully generated --
  spiked directly against the real API and confirmed this fires ONCE PER
  convert() call, not once per connection. That's why SarvamSpeechSession
  below counts sentences sent vs. completion events received, rather than
  treating the first completion event as "the whole response is done".
- Sentence-by-sentence streaming (this module's actual design, not a
  one-shot "wait for the full reply, then speak it") is Sarvam's own
  documented pattern: "send config once, then stream text continuously...
  keep TTS replies chunked into shorter convert() calls." Feeding it
  per-sentence as OpenAI's transcript streams in (instead of waiting for
  the full reply to finish generating) is what lets Sarvam start speaking
  close to when OpenAI's own audio would have, rather than only after the
  entire reply's text is known.
"""

from __future__ import annotations

import asyncio
import base64
import os
import re
from typing import Awaitable, Callable

from sarvamai import SarvamAI
from sarvamai.types import ConfigureConnection, ConfigureConnectionData

from app.services.realtime_turns import bounded_float_env
from app.services.speech_text import to_speakable

_SENTENCE_END_RE = re.compile(r"[.?!]")


def sarvam_tts_enabled() -> bool:
    return (os.getenv("TAMIL_TTS_PROVIDER") or "").strip().lower() == "sarvam"


# The caller only ever hears a female voice: any speaker not on this list of
# Sarvam's female voices is replaced with shreya.
FEMALE_SARVAM_SPEAKERS = frozenset({
    "shreya", "anushka", "manisha", "vidya", "ritu", "priya", "neha", "pooja",
    "simran", "kavya", "ishita", "roopa", "tanya",
})


def resolve_sarvam_speaker() -> str:
    speaker = (os.getenv("SARVAM_TAMIL_SPEAKER") or "shreya").split("#", 1)[0].strip().lower()
    if speaker not in FEMALE_SARVAM_SPEAKERS:
        print(f"[SarvamVoice] '{speaker}' is not a known female speaker; using shreya.")
        return "shreya"
    return speaker


def resolve_sarvam_pace() -> float:
    """bulbul:v3's real accepted range is 0.5-2.0. Default is a deliberate
    ~15% speedup (not 1.0, native pace) -- requested to make the overall
    conversation feel snappier after live testing found the reply-start
    latency itself hard to reduce further; this doesn't touch that latency,
    it only shortens how long each reply takes to finish once it starts."""
    return bounded_float_env("SARVAM_TAMIL_PACE", 1.15, 0.5, 2.0)


def resolve_sarvam_temperature() -> float:
    """bulbul:v3-only. Controls prosodic variation/expressiveness -- lower is
    flatter and more consistent, higher adds natural pitch variation and
    emotional colour but risks artifacts near the top of the range. Sarvam's
    own docs claim a 0.01-2.0 range, but the real API rejects anything above
    1.0 ("Input should be less than or equal to 1") -- confirmed directly
    against the live API, not assumed from the (wrong) docs. Sarvam's own
    default is 0.6 (unset until now, so every call so far used that flat
    default). Raised per real feedback that the voice still sounds like
    it's reading rather than speaking."""
    return bounded_float_env("SARVAM_TAMIL_TEMPERATURE", 0.9, 0.01, 1.0)


def extract_complete_sentences(buffer: str) -> tuple[list[str], str]:
    """Splits accumulated streaming text into complete sentences plus
    whatever trailing text hasn't hit a sentence-ending punctuation mark
    yet. Real DigiDARA transcripts (Tamil script included) consistently use
    plain '.', '?', '!' as sentence enders, so a simple scan is enough --
    this doesn't need real NLP, just a reasonable place to start each
    speak() call so Sarvam isn't waiting for the entire reply."""
    sentences: list[str] = []
    remainder = buffer
    while True:
        match = _SENTENCE_END_RE.search(remainder)
        if not match:
            break
        end = match.end()
        sentence = remainder[:end].strip()
        if sentence:
            sentences.append(sentence)
        remainder = remainder[end:]
    return sentences, remainder


class SarvamStreamingError(Exception):
    """Sarvam synthesis failed; caller should fall back or drop the turn."""


class _Done(Exception):
    """Raised locally (worker thread) to break start_listening()'s blocking
    loop -- either a barge-in (should_continue() went False) or every
    sentence sent so far has been fully synthesized and finish() was called
    (no more text coming). Without this, the connection sits open with
    nothing left to send, and Sarvam's own ~1 minute idle timeout eventually
    closes it with a 408 error that looks like a failure but is really just
    a turn that was never explicitly ended."""


class SarvamSpeechSession:
    """One Sarvam streaming connection, fed sentence-by-sentence as text
    becomes available, instead of collecting a whole reply and sending it
    in one convert() call.

    Usage (mirrors one OpenAI response):
        session = SarvamSpeechSession(on_chunk, should_continue)
        await session.start()
        await session.speak("First sentence.")   # as soon as it's known
        await session.speak("Second sentence.")  # as soon as it's known
        await session.finish()                   # no more text coming

    `on_chunk` is awaited with each raw mulaw audio chunk, in order, on the
    caller's event loop. `should_continue` is polled by both the background
    worker thread and the consumer loop so a barge-in stops playback
    promptly; since Sarvam has no server-side cancel, stopping early means
    the underlying connection is torn down, not paused.
    """

    def __init__(
        self,
        on_chunk: Callable[[bytes], Awaitable[None]],
        should_continue: Callable[[], bool],
    ) -> None:
        self._on_chunk = on_chunk
        self._should_continue = should_continue
        self._loop = asyncio.get_running_loop()
        self._queue: "asyncio.Queue[bytes | None]" = asyncio.Queue()
        self._ws = None
        self._ws_ready = asyncio.Event()
        self._sentences_sent = 0
        self._completions_received = 0
        self._finished = False
        self._start_error: Exception | None = None
        self._worker_error: Exception | None = None
        self._worker_future: "asyncio.Future | None" = None
        self._consumer_task: "asyncio.Task | None" = None

    async def start(self) -> None:
        api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
        if not api_key:
            raise SarvamStreamingError("SARVAM_API_KEY is not configured")
        self._worker_future = self._loop.run_in_executor(None, self._worker, api_key)
        await self._ws_ready.wait()
        if self._start_error is not None:
            raise self._start_error
        self._consumer_task = asyncio.create_task(self._consume())

    def _worker(self, api_key: str) -> None:
        client = SarvamAI(api_subscription_key=api_key)

        def on_message(message) -> None:
            if message.type == "audio":
                self._loop.call_soon_threadsafe(
                    self._queue.put_nowait, base64.b64decode(message.data.audio)
                )
                if not self._should_continue():
                    raise _Done()
            elif message.type == "event":
                self._completions_received += 1
                if not self._should_continue() or (
                    self._finished and self._completions_received >= self._sentences_sent
                ):
                    raise _Done()
            elif message.type == "error":
                raise SarvamStreamingError(str(message.data))

        try:
            with client.text_to_speech_streaming.connect(
                model="bulbul:v3", send_completion_event="true",
            ) as ws:
                ws.on("message", on_message)
                # ws.configure()'s own method signature doesn't accept
                # `temperature` (an SDK-wrapper gap, not an API limitation --
                # confirmed live that the real API accepts it, and that the
                # underlying ConfigureConnectionData model already has the
                # field). Constructing the message directly, the same way
                # configure() does internally, until the SDK adds it.
                ws._send_model(ConfigureConnection(data=ConfigureConnectionData(
                    language_code="ta-IN",
                    speaker=resolve_sarvam_speaker(),
                    pitch=0.0,
                    pace=resolve_sarvam_pace(),
                    loudness=1.0,
                    temperature=resolve_sarvam_temperature(),
                    speech_sample_rate=8000,
                    enable_preprocessing=True,
                    output_audio_codec="mulaw",
                    output_audio_bitrate="128k",
                    min_buffer_size=50,
                    max_chunk_length=150,
                )))
                self._ws = ws
                self._loop.call_soon_threadsafe(self._ws_ready.set)
                if self._sentences_sent == 0 and not self._should_continue():
                    # finish()/stop() already happened before any text was
                    # ever sent (e.g. an empty or instantly-interrupted
                    # reply) -- nothing to listen for.
                    return
                try:
                    ws.start_listening()
                except _Done:
                    pass
        except Exception as exc:
            # Confirmed against real calls: the connection can be accepted,
            # configured, and even stream some real audio successfully, then
            # get closed by Sarvam's server mid-sentence -- surfacing here
            # (not just when self._ws is None) is what lets speak() below
            # detect and raise on a death that happens after it already sent
            # convert()/flush() successfully, which previously went
            # completely undetected and silently truncated the sentence.
            self._worker_error = exc
            if self._ws is None:
                self._start_error = exc
                self._loop.call_soon_threadsafe(self._ws_ready.set)
        finally:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, None)

    async def speak(self, text: str) -> None:
        """Send one more chunk of text (typically one completed sentence) to
        the already-open connection, and confirm Sarvam actually finished
        generating its audio before returning. Safe to call multiple times
        before finish() -- this is the whole point versus one-shot
        synthesis.

        The confirmation matters: convert()/flush() only SEND the request --
        they return as soon as the bytes are on the wire, regardless of
        whether Sarvam ever finishes (or even starts) generating audio for
        them. Confirmed against real calls: Sarvam accepted the connection,
        streamed some real audio for a sentence, then closed it partway
        through -- convert()/flush() had already returned successfully, so
        nothing raised anywhere, and the sentence was silently truncated
        with no error for a caller to catch and retry.
        """
        text = to_speakable(text.strip())
        if not text or self._ws is None or not self._should_continue():
            return
        self._sentences_sent += 1
        target = self._sentences_sent
        await self._loop.run_in_executor(None, self._ws.convert, text)
        await self._loop.run_in_executor(None, self._ws.flush)
        await self._wait_for_completion(target)

    async def _wait_for_completion(self, target: int, timeout: float = 10.0) -> None:
        deadline = self._loop.time() + timeout
        while self._completions_received < target:
            if not self._should_continue():
                return  # a real barge-in stopped this on purpose, not a failure
            if self._worker_future is not None and self._worker_future.done():
                raise SarvamStreamingError(
                    f"Sarvam connection closed before finishing this sentence: {self._worker_error}"
                )
            if self._loop.time() >= deadline:
                raise SarvamStreamingError("Timed out waiting for Sarvam to finish this sentence")
            await asyncio.sleep(0.05)

    async def finish(self) -> None:
        """No more text is coming for this response. Lets already-sent
        sentences finish playing, then stops."""
        self._finished = True
        if self._ws is not None and self._completions_received >= self._sentences_sent:
            # Either nothing was ever sent, or every sentence sent so far
            # already got its completion event back before finish() was
            # even called (plausible for short sentences) -- either way,
            # there's no FUTURE event left to trigger on_message's own stop
            # check, so close directly instead of waiting for one forever.
            await self._loop.run_in_executor(None, self._ws._websocket.close)
        await self._drain()

    async def stop(self) -> None:
        """Barge-in: stop as soon as possible, regardless of what's still
        in flight. should_continue() is expected to now return False."""
        self._finished = True
        if self._ws is not None:
            await self._loop.run_in_executor(None, self._ws._websocket.close)
        await self._drain()

    async def _drain(self) -> None:
        if self._consumer_task is not None:
            await self._consumer_task
        if self._worker_future is not None:
            await self._worker_future

    async def _consume(self) -> None:
        while True:
            chunk = await self._queue.get()
            if chunk is None:
                break
            if not self._should_continue():
                break
            await self._on_chunk(chunk)
