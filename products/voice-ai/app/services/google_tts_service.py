"""Optional Google Cloud Text-to-Speech bridge for live calls -- a cheaper
alternative to ElevenLabs with native Tamil (ta-IN) voices.

Opt-in only: VOICE_TTS_PROVIDER=google (or the older TAMIL_TTS_PROVIDER).
Unset / "elevenlabs" / "sarvam" leave the existing paths untouched.

Mirrors ElevenLabsSpeechSession's public interface (on_chunk,
should_continue, start()/speak()/finish()/stop()) so the realtime call
pipeline and the greeting pre-generation can hold either object.

Google's synthesize endpoint is request/response, not a socket: each
speak() is one HTTPS request for one sentence (sentences already arrive one
at a time from the realtime bridge), returning 8 kHz mu-law -- the format
Plivo plays -- so no transcoding is needed. Audio is forwarded in small
frames and should_continue() is checked between frames, so a barge-in
stops playback within ~100 ms even though the sentence was synthesized
whole.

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
        return _setting("GOOGLE_TTS_ENGLISH_VOICE", DEFAULT_ENGLISH_VOICE)
    return _setting("GOOGLE_TTS_TAMIL_VOICE", DEFAULT_TAMIL_VOICE)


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
    pass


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
        self._client: Optional[httpx.AsyncClient] = None
        self._stopped = False

    @property
    def closed_or_stale(self) -> bool:
        return self._stopped or self._client is None

    async def start(self) -> None:
        if not _setting("GOOGLE_TTS_API_KEY"):
            raise GoogleTTSError("GOOGLE_TTS_API_KEY is not set")
        # One keep-alive HTTPS client per session avoids a TLS handshake per sentence.
        self._client = httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS)

    async def speak(self, text: str) -> None:
        if self._stopped or not self.should_continue():
            return
        spoken = clean_for_google(to_speakable(text))
        if not spoken:
            return
        if self._client is None:
            await self.start()
        audio = await synthesize_mulaw(spoken, self.language, client=self._client)
        for i in range(0, len(audio), FRAME_BYTES):
            if self._stopped or not self.should_continue():
                return
            await self.on_chunk(audio[i:i + FRAME_BYTES])
            await asyncio.sleep(0)

    async def finish(self) -> None:
        await self._close()

    async def stop(self) -> None:
        self._stopped = True
        await self._close()

    async def _close(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            try:
                await client.aclose()
            except Exception:
                pass
