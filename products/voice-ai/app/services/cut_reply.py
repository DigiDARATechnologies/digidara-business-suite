"""Finishing an answer the caller only "ok"-ed over.

Call 341 (2026-10-16): a caller's short "ஓகே" while the AI was talking was
(correctly) treated as speech and stopped playback, but the reply was then
dropped -- the caller had to ask "நீங்க இன்னும் சொல்லி முடிக்கலியே?". When the
caller's whole turn is only an acknowledgement, the cut answer should be
finished instead of moving on. A real question or objection still wins: this
only applies to pure backchannel words.
"""
from __future__ import annotations

import re

_BACKCHANNEL = {
    "ok", "okay", "okey", "k", "hmm", "hm", "mm", "mhm", "uh huh", "yes", "yeah", "yep", "right", "sure", "fine",
    "ஓகே", "ஓக்கே", "ஒகே", "சரி", "சரிங்க", "ம்", "ம்ம்", "ம்ம்ம்", "ஆமா", "ஆமாம்", "ஆம்", "ஹ்ம்",
    "சோக்கே",
}


def is_backchannel(text: str) -> bool:
    cleaned = re.sub(r"[^\w\s஀-௿]", " ", (text or "").lower())
    words = cleaned.split()
    if not words or len(words) > 3:
        return False
    return all(word in _BACKCHANNEL for word in words) or " ".join(words) in _BACKCHANNEL


def continuation_instruction(language: str, heard: str, full: str) -> str:
    heard = (heard or "").strip()
    full = (full or "").strip()
    if (language or "").lower() == "tamil":
        return (
            "Customer 'ok/சரி' மட்டும் சொன்னாங்க, நீ சொல்லிட்டு இருந்த பதில் நடுவுல நின்னுடுச்சு. "
            f"அவங்க கேட்டது: \"{heard}\". முழு பதில்: \"{full}\". "
            "மீதி பகுதியை மட்டும் சுருக்கமாக முடிச்சு சொல்லு; ஆரம்பத்துல இருந்து திரும்ப சொல்லாதே, "
            "'எதைப் பற்றி கேட்கிறீங்க' மாதிரி கேள்வி கேட்காதே."
        )
    return (
        "The customer only acknowledged (ok/hmm) and your previous answer was cut off. "
        f"They heard: \"{heard}\". Your full answer was: \"{full}\". "
        "Briefly finish only the remaining part; do not restart it and do not ask what they mean."
    )
