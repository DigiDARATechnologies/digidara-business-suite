"""
ElevenLabs TTS service — uses httpx directly (NO elevenlabs SDK).

Why no SDK: The official elevenlabs Python SDK installs files with deeply
nested paths (pronunciation_dictionaries/rules/types/...) that exceed
Windows' default 260-character path limit, causing installation to fail
with OSError on Windows machines without Long Path support enabled.

This implementation calls the ElevenLabs REST API directly using httpx
(already in requirements.txt for Sarvam) — zero new dependencies,
no path issues, same speed and quality.

English calls use ElevenLabs (~150-250ms TTS).
Tamil calls use Sarvam (ElevenLabs has no Tamil support).
"""

import hashlib
import io
import os
import wave
from typing import Optional

import httpx
from dotenv import load_dotenv
from app.services.elevenlabs_tts_service import resolve_voice_speed
from app.services.elevenlabs_voices import female_voice_id

load_dotenv(
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env")),
    override=True,
)

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
DEFAULT_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")  # Rachel
TAMIL_VOICE_ID = os.getenv("ELEVENLABS_TAMIL_VOICE_ID", "")
MODEL_ID = os.getenv("ELEVENLABS_MODEL_ID", "eleven_turbo_v2_5")

ELEVENLABS_TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"

# Shared pooled HTTP clients (same pattern as sarvam_service.py)
_async_client: Optional[httpx.AsyncClient] = None
_sync_client: Optional[httpx.Client] = None

# In-memory TTS cache
_CACHE: dict[str, bytes] = {}
_CACHE_MAX = 300


def _is_configured() -> bool:
    return bool(ELEVENLABS_API_KEY) and ELEVENLABS_API_KEY != "your_elevenlabs_api_key_here"


def _cache_key(text: str, voice_id: str) -> str:
    # Speed is part of the key so changing ELEVENLABS_SPEED never replays old clips.
    return hashlib.sha1(f"{voice_id}::{resolve_voice_speed()}::{text.strip()}".encode()).hexdigest()


def _voice_id_for(language: str, explicit_voice_id: Optional[str]) -> str:
    if explicit_voice_id:
        return explicit_voice_id
    if language.strip().lower() == "tamil":
        return TAMIL_VOICE_ID
    return os.getenv("ELEVENLABS_ENGLISH_VOICE_ID", "").strip() or DEFAULT_VOICE_ID


def _get_sync_client() -> httpx.Client:
    global _sync_client
    if _sync_client is None:
        _sync_client = httpx.Client(
            timeout=httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=5.0),
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
        )
    return _sync_client


def _get_async_client() -> httpx.AsyncClient:
    global _async_client
    if _async_client is None:
        _async_client = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=5.0),
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
        )
    return _async_client


def _build_payload(text: str) -> dict:
    return {
        "text": text,
        "model_id": MODEL_ID,
        "output_format": "wav_8000",       # 8kHz WAV — Twilio native, zero conversion
        "optimize_streaming_latency": 4,   # max latency optimization
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
            "style": 0.0,
            "use_speaker_boost": True,
            "speed": resolve_voice_speed(),
        },
    }


def text_to_speech_elevenlabs(
    text: str,
    voice_id: Optional[str] = None,
    language: str = "english",
) -> bytes:
    """
    Synchronous ElevenLabs TTS via direct httpx — used in background threads
    (greeting pre-generation runs outside the asyncio event loop).
    Never falls back to another provider: caller audio is ElevenLabs-only.
    """
    if not _is_configured():
        raise RuntimeError("ELEVENLABS_API_KEY is not configured")

    vid = _voice_id_for(language, voice_id)
    if not vid:
        raise RuntimeError(f"ElevenLabs voice is not configured for {language}")
    key = _cache_key(text, vid)
    if key in _CACHE:
        return _CACHE[key]

    url = ELEVENLABS_TTS_URL.format(voice_id=vid)
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/wav",
    }

    try:
        client = _get_sync_client()
        response = client.post(url, json=_build_payload(text), headers=headers)
        if response.status_code in (200, 201):
            audio_bytes = response.content
            if len(_CACHE) >= _CACHE_MAX:
                _CACHE.pop(next(iter(_CACHE)))
            _CACHE[key] = audio_bytes
            return audio_bytes
        else:
            print(f"[ElevenLabs TTS] HTTP {response.status_code}: {response.text[:200]}")
            raise RuntimeError(f"ElevenLabs API returned {response.status_code}")
    except Exception as e:
        print(f"[ElevenLabs TTS] Error: {e} — falling back to Sarvam")
        raise


def text_to_speech_elevenlabs_wav(
    text: str,
    language: str = "english",
    sample_rate: int = 16000,
    voice_id: Optional[str] = None,
) -> bytes:
    """ElevenLabs TTS as a mono 16-bit PCM WAV file.

    The `Accept: audio/wav` header does not select ElevenLabs' output format --
    only the `output_format` query parameter does, and its default is MP3. So
    raw PCM is requested explicitly and wrapped in a WAV header here. Used for
    the pre-rendered language-menu clip (BUG-019), which must be a WAV.
    """
    if not _is_configured():
        raise RuntimeError("ELEVENLABS_API_KEY is not configured")
    vid = female_voice_id(_voice_id_for(language, voice_id), ELEVENLABS_API_KEY)
    if not vid:
        raise RuntimeError(f"ElevenLabs voice is not configured for {language}")
    response = _get_sync_client().post(
        ELEVENLABS_TTS_URL.format(voice_id=vid),
        params={"output_format": f"pcm_{int(sample_rate)}"},
        json=_build_payload(text),
        headers={"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json"},
    )
    if response.status_code not in (200, 201):
        raise RuntimeError(f"ElevenLabs API returned {response.status_code}: {response.text[:200]}")
    pcm = response.content
    if not pcm:
        raise RuntimeError("ElevenLabs returned no audio")
    if len(pcm) % 2:
        pcm = pcm[:-1]
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(int(sample_rate))
        out.writeframes(pcm)
    return buffer.getvalue()


async def text_to_speech_elevenlabs_async(
    text: str,
    voice_id: Optional[str] = None,
    language: str = "english",
) -> bytes:
    """
    Async ElevenLabs TTS via direct httpx — used in the live call loop.
    Never falls back to another provider: caller audio is ElevenLabs-only.
    """
    if not _is_configured():
        raise RuntimeError("ELEVENLABS_API_KEY is not configured")

    vid = _voice_id_for(language, voice_id)
    if not vid:
        raise RuntimeError(f"ElevenLabs voice is not configured for {language}")
    key = _cache_key(text, vid)
    if key in _CACHE:
        return _CACHE[key]

    url = ELEVENLABS_TTS_URL.format(voice_id=vid)
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/wav",
    }

    try:
        client = _get_async_client()
        response = await client.post(url, json=_build_payload(text), headers=headers)
        if response.status_code in (200, 201):
            audio_bytes = response.content
            if len(_CACHE) >= _CACHE_MAX:
                _CACHE.pop(next(iter(_CACHE)))
            _CACHE[key] = audio_bytes
            return audio_bytes
        else:
            print(f"[ElevenLabs TTS async] HTTP {response.status_code}: {response.text[:200]}")
            raise RuntimeError(f"ElevenLabs API returned {response.status_code}")
    except Exception as e:
        print(f"[ElevenLabs TTS async] Error: {e} — falling back to Sarvam")
        raise


def is_available() -> bool:
    return _is_configured()
