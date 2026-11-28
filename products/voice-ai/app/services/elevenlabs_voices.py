"""ElevenLabs voices: the caller only ever hears a female voice.

A configured ElevenLabs voice is used only when ElevenLabs itself labels it
female. A male voice, an unlabelled voice, or a voice whose label cannot be
read is replaced with Rachel, a female ElevenLabs voice. Used for the
language-menu clip and for live replies on the OpenAI backup path.
"""
from __future__ import annotations

import os
from typing import Optional

import httpx

FEMALE_FALLBACK_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"  # Rachel
_VOICE_GENDER: dict[str, str] = {}  # only successful lookups are cached


def _voice_gender(voice_id: str, api_key: str) -> str:
    """ElevenLabs' own gender label for a voice ('female', 'male', '')."""
    if voice_id not in _VOICE_GENDER:
        response = httpx.get(
            f"https://api.elevenlabs.io/v1/voices/{voice_id}",
            headers={"xi-api-key": api_key}, timeout=5.0,
        )
        response.raise_for_status()
        labels = (response.json() or {}).get("labels") or {}
        _VOICE_GENDER[voice_id] = str(labels.get("gender") or "").strip().lower()
    return _VOICE_GENDER[voice_id]


def female_voice_id(voice_id: str, api_key: Optional[str] = None) -> str:
    """The configured voice if ElevenLabs labels it female, otherwise Rachel."""
    if not voice_id or voice_id == FEMALE_FALLBACK_VOICE_ID:
        return voice_id
    key = (api_key or os.getenv("ELEVENLABS_API_KEY") or "").strip()
    try:
        gender = _voice_gender(voice_id, key)
    except Exception as exc:
        print(f"[ElevenLabsVoice] could not confirm the voice is female ({type(exc).__name__}); using Rachel.")
        return FEMALE_FALLBACK_VOICE_ID
    if gender != "female":
        print(f"[ElevenLabsVoice] configured voice is labelled '{gender or 'unknown'}', not female; using Rachel.")
        return FEMALE_FALLBACK_VOICE_ID
    return voice_id
