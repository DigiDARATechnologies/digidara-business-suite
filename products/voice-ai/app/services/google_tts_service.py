"""Optional Google Cloud Text-to-Speech bridge for live calls -- a cheaper
alternative to ElevenLabs with native Tamil (ta-IN) voices.

Opt-in only: VOICE_TTS_PROVIDER=google (or the older TAMIL_TTS_PROVIDER).
Unset / "elevenlabs" / "sarvam" leave the existing paths untouched.

Mirrors ElevenLabsSpeechSession's public interface (on_chunk,
should_continue, start()/speak()/finish()/stop()) so the realtime call
pipeline and the greeting pre-generation can hold either object.

Live speak() uses Google's bidirectional streaming RPC for each sentence,
forwarding headerless 8 kHz mu-law audio as responses arrive. The existing
sentence queue is unchanged. A gRPC channel is reused across sentences;
each RPC has a finite input and deadline. The REST helper remains available
for callers that explicitly need a completed audio buffer.

Settings:
  GOOGLE_TTS_API_KEY            API key with the Cloud Text-to-Speech API enabled
  GOOGLE_TTS_TAMIL_VOICE        default ta-IN-Chirp3-HD-Kore
  GOOGLE_TTS_ENGLISH_VOICE      default en-IN-Chirp3-HD-Kore
  GOOGLE_TTS_SPEAKING_RATE      optional, e.g. 1.05 (0.25-2.0)
"""

from __future__ import annotations

import asyncio
import base64
import os
import re
from typing import Awaitable, Callable, Optional

import httpx

from app.services.speech_text import to_speakable

SYNTHESIZE_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
DEFAULT_TAMIL_VOICE = "ta-IN-Chirp3-HD-Kore"
DEFAULT_ENGLISH_VOICE = "en-IN-Chirp3-HD-Kore"
SAMPLE_RATE = 8000
# 100 ms of 8 kHz mu-law per frame forwarded to the call.
FRAME_BYTES = 800
REQUEST_TIMEOUT_SECONDS = 10.0


_PLUS_RE = re.compile(r"(\d)\s*\+")
_SLASH_RE = re.compile(r"\s*/\s*")


def clean_for_google(text: str) -> str:
    """Symbols Google reads literally (call 341: "120+" became the maths word
    "கூடல்", "&" the formal "மற்றும்"). Only the Google path uses this."""
    text = _PLUS_RE.sub(r"\1 plus", text)
    text = text.replace("&", " and ")
    text = _SLASH_RE.sub(", ", text)
    text = text.replace("…", ".").replace("—", ", ").replace("–", ", ")
    return re.sub(r"\s{2,}", " ", text).strip()


def _setting(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).split("#", 1)[0].strip()


def google_tts_enabled() -> bool:
    provider = (os.getenv("VOICE_TTS_PROVIDER") or os.getenv("TAMIL_TTS_PROVIDER") or "").strip().lower()
    return provider == "google"


def resolve_google_voice(language: str = "tamil") -> str:
    if (language or "").strip().lower() == "english":
        return female_google_voice(_setting("GOOGLE_TTS_ENGLISH_VOICE", DEFAULT_ENGLISH_VOICE))
    return female_google_voice(_setting("GOOGLE_TTS_TAMIL_VOICE", DEFAULT_TAMIL_VOICE))


def female_google_voice(voice: str) -> str:
    """Chirp3-HD voices are named after Gemini voices ('ta-IN-Chirp3-HD-Kore'):
    a male one (e.g. '-Puck') is replaced with the female Kore voice."""
    from app.services.gemini_voices import FEMALE_GEMINI_VOICES, MALE_GEMINI_VOICES
    prefix, _, name = voice.rpartition("-")
    if "Chirp3-HD" in prefix and name not in FEMALE_GEMINI_VOICES:
        kind = "a male" if name in MALE_GEMINI_VOICES else "not a female"
        print(f"[GoogleVoice] '{voice}' is {kind} voice; using Kore.")
        return f"{prefix}-Kore"
    return voice


def language_code_for_voice(voice: str) -> str:
    """'ta-IN-Chirp3-HD-Kore' -> 'ta-IN'."""
    parts = voice.split("-")
    return "-".join(parts[:2]) if len(parts) >= 2 else "ta-IN"


def strip_wav_header(audio: bytes) -> bytes:
    """Google wraps encoded audio in a RIFF/WAV container; return only the
    samples of the 'data' chunk (or the input unchanged if it has none)."""
    if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        return audio
    pos = 12
    while pos + 8 <= len(audio):
        chunk_id = audio[pos:pos + 4]
        size = int.from_bytes(audio[pos + 4:pos + 8], "little")
        if chunk_id == b"data":
            return audio[pos + 8:pos + 8 + size]
        pos += 8 + size + (size & 1)
    return audio


class GoogleTTSError(Exception):
    def __init__(self, message: str, *, audio_started: bool = False):
        super().__init__(message)
        self.audio_started = audio_started


def _streaming_client():
    # Lazy imports keep the other providers independent of Google SDK startup.
    from google.api_core.client_options import ClientOptions
    from google.cloud import texttospeech_v1 as tts
    return tts.TextToSpeechAsyncClient(
        client_options=ClientOptions(api_key=_setting("GOOGLE_TTS_API_KEY")),
    )


async def _streaming_requests(text: str, language: str):
    from google.cloud import texttospeech_v1 as tts
    request = build_request(text, language)
    audio = request["audioConfig"]
    config = tts.StreamingSynthesizeConfig(
        voice=tts.VoiceSelectionParams(
            name=request["voice"]["name"], language_code=request["voice"]["languageCode"],
        ),
        streaming_audio_config=tts.StreamingAudioConfig(
            audio_encoding=tts.AudioEncoding.MULAW,
            sample_rate_hertz=SAMPLE_RATE,
            **({"speaking_rate": audio["speakingRate"]} if "speakingRate" in audio else {}),
        ),
    )
    yield tts.StreamingSynthesizeRequest(streaming_config=config)
    yield tts.StreamingSynthesizeRequest(input=tts.StreamingSynthesisInput(text=text))


def build_request(text: str, language: str) -> dict:
    voice = resolve_google_voice(language)
    audio_config: dict = {"audioEncoding": "MULAW", "sampleRateHertz": SAMPLE_RATE}
    rate = _setting("GOOGLE_TTS_SPEAKING_RATE")
    if rate:
        try:
            audio_config["speakingRate"] = max(0.25, min(2.0, float(rate)))
        except ValueError:
            pass
    return {
        "input": {"text": text},
        "voice": {"languageCode": language_code_for_voice(voice), "name": voice},
        "audioConfig": audio_config,
    }


async def synthesize_mulaw(text: str, language: str = "tamil", client: Optional[httpx.AsyncClient] = None) -> bytes:
    key = _setting("GOOGLE_TTS_API_KEY")
    if not key:
        raise GoogleTTSError("GOOGLE_TTS_API_KEY is not set")
    body = build_request(text, language)
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS)
    try:
        resp = await client.post(SYNTHESIZE_URL, params={"key": key}, json=body)
    finally:
        if owns_client:
            await client.aclose()
    if resp.status_code != 200:
        raise GoogleTTSError(f"Google TTS HTTP {resp.status_code}: {resp.text[:160]}")
    content = (resp.json() or {}).get("audioContent")
    if not content:
        raise GoogleTTSError("Google TTS returned no audio")
    return strip_wav_header(base64.b64decode(content))


class GoogleSpeechSession:
    """Same contract as ElevenLabsSpeechSession: start() once, speak() each
    sentence as it is known, finish() when the reply is complete, stop() on
    barge-in or hangup."""

    def __init__(
        self,
        on_chunk: Callable[[bytes], Awaitable[None]],
        should_continue: Callable[[], bool],
        language: str = "tamil",
    ) -> None:
        self.on_chunk = on_chunk
        self.should_continue = should_continue
        self.language = language
        self._client = None
        self._speak_task: Optional[asyncio.Task] = None
        self._stopped = False

    @property
    def closed_or_stale(self) -> bool:
        return self._stopped or self._client is None

    async def start(self) -> None:
        if not _setting("GOOGLE_TTS_API_KEY"):
            raise GoogleTTSError("GOOGLE_TTS_API_KEY is not set")
        if self._stopped or self._client is not None:
            return
        self._client = _streaming_client()

    async def speak(self, text: str) -> None:
        if self._stopped or not self.should_continue():
            return
        spoken = clean_for_google(to_speakable(text))
        if not spoken:
            return
        if self._client is None:
            await self.start()
        task = asyncio.create_task(self._stream_sentence(spoken))
        self._speak_task = task
        try:
            await task
        except asyncio.CancelledError:
            if not self._stopped:
                raise
        finally:
            if self._speak_task is task:
                self._speak_task = None

    async def _stream_sentence(self, text: str) -> None:
        stream = None
        audio_started = False
        try:
            stream = await self._client.streaming_synthesize(
                requests=_streaming_requests(text, self.language),
                timeout=REQUEST_TIMEOUT_SECONDS, retry=None,
            )
            async for response in stream:
                audio = response.audio_content
                for i in range(0, len(audio), FRAME_BYTES):
                    if self._stopped or not self.should_continue():
                        return
                    # Set before the callback: a transport error may occur after
                    # the caller has already received some audio.
                    audio_started = True
                    await self.on_chunk(audio[i:i + FRAME_BYTES])
                    await asyncio.sleep(0)
            if not audio_started and not self._stopped and self.should_continue():
                raise GoogleTTSError("Google streaming TTS returned no audio")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            # Google errors can contain request details/API keys. The caller's
            # existing recovery logger must receive a safe error string.
            raise GoogleTTSError(
                f"Google streaming TTS failed ({type(exc).__name__})",
                audio_started=audio_started,
            ) from None
        finally:
            if stream is not None:
                stream.cancel()

    async def finish(self) -> None:
        await self._close()

    async def stop(self) -> None:
        self._stopped = True
        await self._close()

    async def _close(self) -> None:
        task = self._speak_task
        if task is not None and task is not asyncio.current_task():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        client, self._client = self._client, None
        if client is not None:
            try:
                await client.transport.close()
            except Exception:
                pass
