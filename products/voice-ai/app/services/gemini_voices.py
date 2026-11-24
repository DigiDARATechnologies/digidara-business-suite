"""Gemini prebuilt voices: the caller only ever hears a female voice.

24 Nov 2026: a live call was reported switching from a female to a male
voice. Any voice setting (GEMINI_LIVE_VOICE, TAMIL_TTS_SPEAKER,
GEMINI_TAMIL_VOICE) that is not one of Gemini's female voices is replaced
with Kore, so a typo or a male voice name in .env can never reach a call.
Genders are from Google's Gemini speech voice list.
"""
from __future__ import annotations

from typing import Optional

DEFAULT_FEMALE_VOICE = "Kore"

FEMALE_GEMINI_VOICES = frozenset({
    "Zephyr", "Kore", "Leda", "Aoede", "Callirrhoe", "Autonoe", "Despina",
    "Erinome", "Laomedeia", "Achernar", "Gacrux", "Pulcherrima",
    "Vindemiatrix", "Sulafat",
})

MALE_GEMINI_VOICES = frozenset({
    "Puck", "Charon", "Fenrir", "Orus", "Enceladus", "Iapetus", "Umbriel",
    "Algieba", "Algenib", "Rasalgethi", "Alnilam", "Schedar", "Achird",
    "Zubenelgenubi", "Sadachbia", "Sadaltager",
})


def female_voice(requested: Optional[str]) -> str:
    """The requested voice if it is a female Gemini voice, otherwise Kore."""
    name = (requested or "").split("#", 1)[0].strip()
    match = next((v for v in FEMALE_GEMINI_VOICES if v.lower() == name.lower()), None)
    if match:
        return match
    if name:
        kind = "a male" if name.lower() in {v.lower() for v in MALE_GEMINI_VOICES} else "not a female"
        print(f"[GeminiVoice] '{name}' is {kind} Gemini voice; using {DEFAULT_FEMALE_VOICE}.")
    return DEFAULT_FEMALE_VOICE
