"""Backup voice for when the primary TTS provider (ElevenLabs/Sarvam) fails.

9 Oct 2026: ElevenLabs credits ran out twice mid-call; every sentence after
that failed and the caller heard silence ("hello, I can't hear you"). A failed
sentence is now spoken with OpenAI's speech API instead -- a different voice,
but never silence. Output is converted to the 8 kHz mu-law the phone line
(and play_sarvam_chunk_to_plivo) expects.
"""

from __future__ import annotations

import os
import time
import warnings
from typing import List, Optional

import httpx

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    import audioop  # noqa: E402  (stdlib up to 3.12; the backend runs 3.11)

SPEECH_URL = "https://api.openai.com/v1/audio/speech"
SOURCE_RATE = 24000  # OpenAI "pcm" output: 24 kHz, 16-bit, mono
CHUNK_BYTES = 1600   # 200 ms of 8 kHz mu-law per packet
# After a failure, skip the primary provider for this long (it is out of
# credits or down) so each sentence doesn't wait for a doomed retry first.
PRIMARY_COOLDOWN_SECONDS = 300

_primary_failed_at: Optional[float] = None


def note_primary_failure() -> None:
    global _primary_failed_at
    _primary_failed_at = time.monotonic()


def primary_recently_failed() -> bool:
    return _primary_failed_at is not None and time.monotonic() - _primary_failed_at < PRIMARY_COOLDOWN_SECONDS


def is_quota_error(exc: BaseException) -> bool:
    text = str(exc).lower()
    return "quota" in text or "credits" in text or "401" in text or "unauthorized" in text


def pcm24k_to_mulaw8k(pcm: bytes) -> bytes:
    if len(pcm) % 2:
        pcm = pcm[:-1]
    resampled, _ = audioop.ratecv(pcm, 2, 1, SOURCE_RATE, 8000, None)
    return audioop.lin2ulaw(resampled, 2)


def split_chunks(audio: bytes) -> List[bytes]:
    return [audio[i:i + CHUNK_BYTES] for i in range(0, len(audio), CHUNK_BYTES)]


async def synthesize_mulaw(text: str, language: str, api_key: Optional[str]) -> List[bytes]:
    """Speak one sentence with OpenAI TTS; returns 8 kHz mu-law chunks."""
    key = (api_key or os.getenv("OPENAI_API_KEY") or "").strip()
    if not key or not (text or "").strip():
        return []
    spoken = "Tamil" if language == "tamil" else "Indian English"
    payload = {
        "model": os.getenv("FALLBACK_TTS_MODEL", "gpt-4o-mini-tts"),
        "voice": os.getenv("FALLBACK_TTS_VOICE", "coral"),
        "input": text,
        "response_format": "pcm",
        "instructions": f"Speak naturally and warmly in {spoken}, like a friendly phone counsellor, at a calm pace.",
    }
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            SPEECH_URL, headers={"Authorization": f"Bearer {key}"}, json=payload,
        )
        response.raise_for_status()
        return split_chunks(pcm24k_to_mulaw8k(response.content))
