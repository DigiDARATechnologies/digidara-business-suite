"""Optional ElevenLabs streaming TTS bridge for Tamil calls -- a second
provider tested alongside Sarvam, opt-in via TAMIL_TTS_PROVIDER=elevenlabs
(default unset/"sarvam" leaves the existing Sarvam path fully unchanged).

Why: real teammate feedback on the live Sarvam voice ("ritu"/"tanya") was
that it still didn't sound native Tamil, and this session's own latency
tracing found Sarvam's real per-sentence synthesis time running 2.7-3.2s
for a full sentence via the REST endpoint (the streaming socket used live
is faster, but still the larger single lever available without changing
the LLM). ElevenLabs' own claim is ~75ms first-byte latency on its
`eleven_flash_v2_5` model, and its shared voice library has Tamil voices
built specifically for a conversational, code-switched ("Tanglish")
register -- confirmed directly against the real /v1/shared-voices API,
not assumed from marketing copy.

Deliberately mirrors SarvamSpeechSession's exact public interface
(on_chunk, should_continue, start()/speak()/finish()/stop()) so it's a
drop-in alternative wherever the live call pipeline holds a TTS session --
see app/api/openai_realtime.py's sarvam_tts_worker() and
app/services/realtime_prewarm.py's greeting pre-synthesis, neither of
which needs to know which provider produced the session object.

Protocol note, stated honestly rather than overclaimed: ElevenLabs' single-
context streaming endpoint (used here) has no explicit "this sentence's
audio is fully generated" event the way Sarvam's send_completion_event
does -- that per-context completion signal only exists on ElevenLabs' more
complex Multi-Context API. speak() below instead waits for a short idle
period after the last audio chunk arrives (IDLE_COMPLETION_SECONDS) as a
completion heuristic. This is weaker than Sarvam's explicit signal and is
flagged here on purpose: a real "connection died mid-sentence" failure may
be detected later, or via the idle-timeout path, rather than immediately.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
from typing import Awaitable, Callable, Optional

import websockets

from app.services.speech_text import to_speakable

ELEVENLABS_WS_HOST = "wss://api.elevenlabs.io/v1/text-to-speech"

# Confirmed directly against ElevenLabs' own docs: eleven_flash_v2_5
# supports Tamil among its 32 languages and is their lowest-latency model
# (~75ms claimed first-byte) -- the model this test is specifically
# evaluating against Sarvam's measured per-sentence synthesis time.
DEFAULT_MODEL_ID = "eleven_flash_v2_5"
# Matches the legacy outbound ElevenLabs default.  Deployments can override
# it with ELEVENLABS_ENGLISH_VOICE_ID without changing code.
DEFAULT_ENGLISH_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"

# No explicit per-sentence completion event exists on this endpoint (see
# module docstring) -- this is how long to wait with no new audio chunk
# arriving before treating the current speak() call as done.
IDLE_COMPLETION_SECONDS = 0.5
# Hard ceiling regardless of idle detection, so a truly stuck connection
# doesn't block the caller (matching SarvamSpeechSession's own timeout
# philosophy in _wait_for_completion).
MAX_COMPLETION_WAIT_SECONDS = 10.0
# How long finish() waits for the server to close on its own after the
# end-of-stream signal, before closing it directly itself. Unconfirmed
# whether ElevenLabs' server does this proactively at all -- this bounds
# the wait either way instead of risking an unbounded stall.
FINISH_GRACE_SECONDS = 1.0
# ElevenLabs closes an inactive TTS WebSocket after 20 seconds by default.
# Request the documented maximum on the server as a safety net and refresh the
# timer locally well before that default.  The local keepalive matters when a
# proxy/provider ignores the query parameter or closes early.
INACTIVITY_TIMEOUT_SECONDS = 180
KEEPALIVE_INTERVAL_SECONDS = 15.0


def elevenlabs_tts_enabled() -> bool:
    """Whether caller-facing realtime speech must be synthesized by ElevenLabs.

    VOICE_TTS_PROVIDER is the product-wide setting.  The older Tamil-only
    setting remains a compatibility alias for existing deployments.
    """
    provider = (
        os.getenv("VOICE_TTS_PROVIDER")
        or os.getenv("TAMIL_TTS_PROVIDER")
        or ""
    ).strip().lower()
    return provider == "elevenlabs"


def resolve_elevenlabs_voice_id(language: str = "tamil") -> str:
    """Resolve a language-specific ElevenLabs voice without cross-language reuse."""
    if language.strip().lower() == "english":
        return (
            os.getenv("ELEVENLABS_ENGLISH_VOICE_ID")
            or os.getenv("ELEVENLABS_VOICE_ID")
            or DEFAULT_ENGLISH_VOICE_ID
        ).strip()
    return (os.getenv("ELEVENLABS_TAMIL_VOICE_ID") or "").strip()


DEFAULT_VOICE_SPEED = 0.9


def resolve_voice_speed() -> float:
    """Speaking rate for ElevenLabs (allowed 0.7-1.2, provider default 1.0).

    Testers found Tamil at 1.0 too fast to follow on a phone line; 0.9 keeps
    the flow natural but easier to understand. ELEVENLABS_SPEED overrides."""
    try:
        speed = float(os.getenv("ELEVENLABS_SPEED") or DEFAULT_VOICE_SPEED)
    except ValueError:
        speed = DEFAULT_VOICE_SPEED
    return min(1.2, max(0.7, speed))


def resolve_elevenlabs_model() -> str:
    return (os.getenv("ELEVENLABS_MODEL_ID") or DEFAULT_MODEL_ID).strip()


class ElevenLabsStreamingError(Exception):
    """ElevenLabs synthesis failed; caller should fall back or drop the turn."""


class ElevenLabsSpeechSession:
    """One ElevenLabs streaming connection, fed sentence-by-sentence, mirroring
    SarvamSpeechSession's usage:

        session = ElevenLabsSpeechSession(on_chunk, should_continue)
        await session.start()
        await session.speak("First sentence.")
        await session.speak("Second sentence.")
        await session.finish()

    Unlike Sarvam's SDK (a sync client bridged onto the event loop via a
    background thread), ElevenLabs' protocol is simple enough to talk to
    directly with the `websockets` library already used elsewhere in this
    codebase (e.g. the OpenAI Realtime connection) -- no thread needed.
    """

    def __init__(
        self,
        on_chunk: Callable[[bytes], Awaitable[None]],
        should_continue: Callable[[], bool],
        language: str = "tamil",
    ) -> None:
        self._on_chunk = on_chunk
        self._should_continue = should_continue
        self._language = language
        self._ws: Optional[websockets.WebSocketClientProtocol] = None
        self._listen_task: Optional[asyncio.Task] = None
        self._last_chunk_at: Optional[float] = None
        self._chunks_since_flush = 0
        self._closed_by_server = False
        self._listen_error: Optional[Exception] = None
        self._finished = False
        self._last_text_sent_at: Optional[float] = None
        self._send_lock = asyncio.Lock()
        self._keepalive_task: Optional[asyncio.Task] = None

    @property
    def closed_or_stale(self) -> bool:
        """Whether this session must not be reused for another sentence."""
        return self._finished or self._closed_by_server or self._ws is None

    async def start(self) -> None:
        api_key = (os.getenv("ELEVENLABS_API_KEY") or "").strip()
        if not api_key:
            raise ElevenLabsStreamingError("ELEVENLABS_API_KEY is not configured")
        from app.services.elevenlabs_voices import female_voice_id
        voice_id = resolve_elevenlabs_voice_id(self._language)
        if voice_id:
            # Checked once per voice, then cached; off the event loop.
            voice_id = await asyncio.to_thread(female_voice_id, voice_id, api_key)
        if not voice_id:
            raise ElevenLabsStreamingError(
                f"ElevenLabs voice is not configured for {self._language}"
            )
        url = (
            f"{ELEVENLABS_WS_HOST}/{voice_id}/stream-input"
            f"?model_id={resolve_elevenlabs_model()}&output_format=ulaw_8000"
            f"&inactivity_timeout={INACTIVITY_TIMEOUT_SECONDS}"
        )
        try:
            self._ws = await websockets.connect(
                url, additional_headers={"xi-api-key": api_key},
            )
            # Required first message on this endpoint -- initial text MUST
            # be a single space, per ElevenLabs' own documented protocol.
            await self._send({
                "text": " ",
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "speed": resolve_voice_speed()},
            })
        except Exception as exc:
            raise ElevenLabsStreamingError(str(exc)) from exc
        self._listen_task = asyncio.create_task(self._listen())
        self._keepalive_task = asyncio.create_task(self._keepalive())

    async def _send(self, payload: dict) -> None:
        if self._ws is None:
            raise ElevenLabsStreamingError("ElevenLabs WebSocket is not connected")
        async with self._send_lock:
            await self._ws.send(json.dumps(payload))
            self._last_text_sent_at = asyncio.get_running_loop().time()

    async def _keepalive(self) -> None:
        """Keep an otherwise healthy call-scoped socket alive without audio.

        A literal space is ElevenLabs' documented keepalive; an empty string
        is EOS and must never be used here.  The send lock keeps this control
        frame ordered with real sentence text.
        """
        try:
            while not self._finished and not self._closed_by_server:
                await asyncio.sleep(KEEPALIVE_INTERVAL_SECONDS)
                if (
                    self._finished or self._closed_by_server or self._ws is None
                    or not self._should_continue()
                ):
                    return
                last_sent = self._last_text_sent_at
                now = asyncio.get_running_loop().time()
                if last_sent is None or now - last_sent >= KEEPALIVE_INTERVAL_SECONDS:
                    try:
                        await self._send({"text": " "})
                    except Exception as exc:
                        self._closed_by_server = True
                        self._listen_error = exc
                        return
        except asyncio.CancelledError:
            raise

    async def _listen(self) -> None:
        assert self._ws is not None
        try:
            async for raw in self._ws:
                if not self._should_continue():
                    break
                message = json.loads(raw)
                audio_b64 = message.get("audio")
                if audio_b64:
                    self._last_chunk_at = asyncio.get_running_loop().time()
                    self._chunks_since_flush += 1
                    await self._on_chunk(base64.b64decode(audio_b64))
                if message.get("isFinal"):
                    break
        except websockets.exceptions.ConnectionClosed as exc:
            self._closed_by_server = True
            self._listen_error = exc
        except asyncio.CancelledError:
            # This task being cancelled (e.g. finish()'s own grace-period
            # wait_for timing out) does NOT mean the remote actually closed
            # the connection -- must not set _closed_by_server here, or
            # finish()'s own fallback close() never runs, silently leaking
            # the connection. Propagate normally rather than swallowing it.
            raise
        except Exception as exc:
            self._listen_error = exc
            self._closed_by_server = True

    async def speak(self, text: str) -> None:
        text = to_speakable(text.strip())
        if not text or not self._should_continue():
            return
        if self.closed_or_stale:
            raise ElevenLabsStreamingError(
                f"ElevenLabs session is closed/stale before synthesis: {self._listen_error}"
            )
        self._chunks_since_flush = 0
        self._last_chunk_at = None
        try:
            await self._send({"text": f"{text} ", "flush": True})
        except Exception as exc:
            raise ElevenLabsStreamingError(str(exc)) from exc
        await self._wait_for_idle_completion()

    async def _wait_for_idle_completion(self) -> None:
        """See the module docstring's protocol note: this endpoint has no
        explicit per-sentence completion event, so idle time since the last
        chunk is used as a heuristic instead of a guarantee."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + MAX_COMPLETION_WAIT_SECONDS
        while True:
            if not self._should_continue():
                return  # a real barge-in stopped this on purpose, not a failure
            if self._closed_by_server:
                if self._chunks_since_flush == 0:
                    raise ElevenLabsStreamingError(
                        f"ElevenLabs connection closed before any audio for this "
                        f"sentence arrived: {self._listen_error}"
                    )
                return
            if (
                self._last_chunk_at is not None
                and loop.time() - self._last_chunk_at >= IDLE_COMPLETION_SECONDS
            ):
                return
            if loop.time() >= deadline:
                raise ElevenLabsStreamingError(
                    "Timed out waiting for ElevenLabs to finish this sentence"
                )
            await asyncio.sleep(0.05)

    async def finish(self) -> None:
        """No more text is coming for this response. Signals end of stream
        and gives the server a brief window to flush any trailing audio --
        but does NOT assume it will proactively close the connection after
        that signal, since that behavior isn't confirmed anywhere in
        ElevenLabs' documented protocol. Closing it here either way is what
        keeps this bounded instead of risking a real multi-second stall on
        every single reply if that assumption turned out to be wrong."""
        self._finished = True
        if self._ws is not None and not self._closed_by_server:
            try:
                await self._send({"text": ""})
            except Exception:
                pass
            if self._listen_task is not None:
                try:
                    await asyncio.wait_for(self._listen_task, timeout=FINISH_GRACE_SECONDS)
                except (asyncio.TimeoutError, Exception):
                    pass
            if not self._closed_by_server:
                try:
                    await self._ws.close()
                except Exception:
                    pass
        await self._drain()

    async def stop(self) -> None:
        """Barge-in: stop as soon as possible, regardless of what's still
        in flight."""
        self._finished = True
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
        await self._drain()

    async def _drain(self) -> None:
        if self._keepalive_task is not None and not self._keepalive_task.done():
            self._keepalive_task.cancel()
            try:
                await self._keepalive_task
            except asyncio.CancelledError:
                pass
        # Both callers (finish()/stop()) already close the connection
        # before reaching here, so the listen task should end almost
        # immediately -- this is a short safety-net bound, not the
        # primary wait. The task may already be done/cancelled by the
        # time this runs (finish() can have its own wait_for() time out
        # first, which cancels it) -- awaiting an already-cancelled task
        # raises asyncio.CancelledError, which is a BaseException in
        # modern Python, not an Exception, so it must be caught
        # explicitly or it propagates out of this best-effort cleanup.
        if self._listen_task is not None and not self._listen_task.done():
            try:
                await asyncio.wait_for(self._listen_task, timeout=2.0)
            except (asyncio.TimeoutError, asyncio.CancelledError, Exception):
                self._listen_task.cancel()
