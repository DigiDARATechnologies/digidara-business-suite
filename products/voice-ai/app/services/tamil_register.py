"""Adaptive spoken-register guidance for Tamil voice turns."""

from __future__ import annotations

import re
from typing import Literal


TamilRegister = Literal["tamil", "tanglish", "mixed"]

_TAMIL_CHAR_RE = re.compile(r"[\u0b80-\u0bff]")
_LATIN_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


# Tamil STT writes the spoken letters "AI" as ஏய் (which alone means "hey")
# or ஏஐ. Call 287: "ஏய் ஸ்கில்ஸ்", "ஏய் கோர்ஸ்" three times, and the agent kept
# answering Python Full Stack. Rewritten only before a course/skill word.
_AI_SPELLED_RE = re.compile(
    r"(?:ஏ\s?ஐ|ஏஐ|ஏய்|ஏயை|ஏயி)(?=\s*(?:கோர்ஸ்|கோசர்|course|ஸ்கில்|skill|எம்\s?எல்|ml\b|"
    r"மெஷின்|machine|இன்டர்ன்ஷிப்|இன்டென்சிப்|internship|சிஸ்டம்|system|ஏஜென்ட்|agent|"
    r"டூல்|tool|சம்ம?ந்த|related|பத்தி|பற்றி|சார்ந்த|ப்ரோக்ராம்|program|ட்ரெயினிங்|training|"
    r"இன்ஜினியர்|engineer|டெவலப்|develop))",
    re.IGNORECASE,
)


def normalize_ai_mentions(text: str) -> str:
    """"ஏய் கோர்ஸ்" -> "AI கோர்ஸ்"; "ஏய், சொல்லு" is left alone."""
    return _AI_SPELLED_RE.sub("AI", text) if text else text


def detect_tamil_register(transcript: str) -> TamilRegister:
    """Classify the transcript conservatively for response-style mirroring."""
    text = (transcript or "").strip()
    lowered = text.casefold()
    if any(phrase in lowered for phrase in ("தமிழ்ல பேச", "தமிழில் பேச", "pure tamil")):
        return "tamil"
    if any(phrase in lowered for phrase in ("tanglish", "english mix", "mix பண்ணி")):
        return "tanglish"

    tamil_chars = len(_TAMIL_CHAR_RE.findall(text))
    latin_words = len(_LATIN_WORD_RE.findall(text))
    if tamil_chars and latin_words >= 3:
        return "mixed"
    if tamil_chars:
        return "tamil"
    return "tanglish"


def tamil_register_instruction(transcript: str) -> str:
    """Return audio-response guidance without changing factual behavior."""
    register = detect_tamil_register(transcript)
    shared = (
        "Infer the caller's actual spoken register from the audio as the primary "
        "signal; use the transcript only as a hint because Tamil STT may rewrite "
        "spoken Tanglish in Tamil script. Keep a clear Tamil Nadu pronunciation. "
    )
    style_example = (
        "Speak like an ordinary Tamil Nadu person chatting on the phone, not like a "
        "formal announcement or written Tamil — loose, casual sentence structure with "
        "familiar English words dropped in naturally, e.g. 'நீங்க என்ன பண்றீங்க, உங்களுக்கு "
        "என்ன மாதிரி course வேணும், இந்த course எடுத்தா future-ல நல்ல value and job "
        "offers கிடைக்கும்' — not textbook-correct, grammatically stiff Tamil. "
        # Written-Tamil words that real calls (229-235, 2026-10-04) still used.
        "Always say the spoken form, never the written one: course (not பாடநெறி), இருக்கு "
        "(not இருக்கிறது), நீங்க/உங்க (not நீங்கள்/உங்களுடைய), பண்ணி/பண்றோம் (not "
        "செய்து/செய்கிறோம்), வேணும் (not வேண்டும்), பத்தி (not பற்றி), தெரியல (not "
        "தெரியவில்லை), சொல்லுங்க (not சொல்லுங்கள்), சொல்றேன் (not பதில் தருகிறேன்), "
        # Call 236 (2026-10-05) still used these.
        "பக்கத்துல (not அருகில்), தமிழ்ல (not தமிழில்), ஆமா (not ஆமாம்); "
        "drop தயவு செய்து. "
        # ClickUp (Janani, 6 Oct): "3 months" came out as "three maasam".
        "Say a number with a Tamil unit in Tamil words, never an English number "
        "before a Tamil word: மூணு மாசம் (not three maasam / 3 மாசம்), ஆறு மாசம், "
        "ரெண்டு வாரம், ஒரு வருஷம். Keep English units fully English (3 months)."
    )
    if register == "tamil":
        return (
            shared
            + "Reply mainly in natural spoken Tamil. Use English only for familiar "
            "course/technology terms the caller would normally use; avoid unnecessary "
            "English sentences and avoid formal literary Tamil. " + style_example
        )
    if register == "mixed":
        return (
            shared
            + "Reply in balanced spoken Tamil/Tanglish, lightly matching the caller's "
            "mix. Keep Tamil grammar natural and do not increase the amount of English "
            "beyond the caller's style. Even when the caller uses several English "
            "words or phrases, every sentence you speak must still be built on Tamil "
            "grammar — never answer in a fully English sentence. " + style_example
        )
    return (
        shared
        + "Reply in natural Tamil Nadu Tanglish with Tamil sentence structure and "
        "familiar English course/technology words. Do not switch to fully English, "
        "and do not use awkward word-by-word romanized pronunciation. " + style_example
    )
