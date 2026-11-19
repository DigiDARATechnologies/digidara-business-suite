"""Short spoken acknowledgements played while the AI works out its reply.

8 Oct 2026 (user request, every tenant): a caller waited ~4.3 s in silence
after speaking (speech-end detection ~1.0 s, transcription ~0.6 s, OpenAI's
first words ~1.1 s, voice + phone ~1.0 s). A neutral "சரி…" / "Okay…" played
as soon as the turn is understood makes the line feel alive; the real answer
follows straight after it in the same voice.

The clips are generic -- never business specific -- so one cache serves all
tenants. They are synthesized once per voice/speed through the same
ElevenLabs streaming session live calls use, so they sound identical, and are
then replayed instantly (no TTS wait) as raw 8 kHz mu-law chunks.
"""

from __future__ import annotations

import asyncio
import itertools
from typing import Dict, List, Optional, Tuple

from app.services.elevenlabs_tts_service import (
    ElevenLabsSpeechSession,
    elevenlabs_tts_enabled,
    resolve_elevenlabs_voice_id,
    resolve_voice_speed,
)
from app.services.google_tts_service import (
    GoogleSpeechSession,
    google_tts_enabled,
    resolve_google_voice,
)

FILLERS: Dict[str, Tuple[str, ...]] = {
    "tamil": ("ம்ம்.", "ம்ம், ஓகே.", "ஒரு நிமிஷம்."),
    "english": ("Okay.", "Sure.", "One moment."),
}

# How long after the reply was requested to wait before playing a filler: if
# the reply's own voice is already on its way by then, no filler is needed.
FILLER_DELAY_SECONDS = 0.25
# One-word turns ("ok", "சரி") get a quick reply anyway; no filler. Two
# words is enough for a real question: Tamil ASR rarely writes "?" and
# "ஃபீஸ் எவ்வளவு" ("how much is the fee") is two words (19 Nov 2026). A
# quick reply still skips the filler: it only plays if no reply text has
# arrived FILLER_DELAY_SECONDS after the reply was requested.
MIN_CALLER_WORDS = 2

_cache: Dict[Tuple[str, str, float, str], List[bytes]] = {}
_building: Dict[Tuple[str, str, float], asyncio.Task] = {}
_rotation: Dict[str, "itertools.cycle"] = {}


def _key(language: str) -> Tuple[str, str, float]:
    # 13 Nov 2026: live speech moved to Google on 16 Oct, but fillers were
    # ElevenLabs-only, so none played in calls 465-477 (0 of 195 turns).
    # The clip must come from the same voice the reply uses.
    if google_tts_enabled():
        return (language, f"google:{resolve_google_voice(language)}", 0.0)
    return (language, resolve_elevenlabs_voice_id(language) or "", resolve_voice_speed())


def _provider_available(language: str) -> bool:
    if google_tts_enabled():
        return bool(resolve_google_voice(language))
    return elevenlabs_tts_enabled() and bool(resolve_elevenlabs_voice_id(language))


async def _synthesize(language: str, text: str) -> List[bytes]:
    chunks: List[bytes] = []

    async def on_chunk(raw: bytes) -> None:
        chunks.append(raw)

    if google_tts_enabled():
        session = GoogleSpeechSession(on_chunk, lambda: True, language=language)
    else:
        session = ElevenLabsSpeechSession(on_chunk, lambda: True, language=language)
    await session.start()
    try:
        await session.speak(text)
    finally:
        await session.stop()
    return chunks


async def _build(language: str) -> None:
    lang, voice, speed = _key(language)
    for text in FILLERS.get(language, ()):
        try:
            chunks = await _synthesize(language, text)
        except Exception as exc:  # a missing clip just means no filler
            print(f"[ThinkingFiller] could not synthesize {text!r} ({language}): {type(exc).__name__}")
            continue
        if chunks:
            _cache[(lang, voice, speed, text)] = chunks


def warm(language: str) -> None:
    """Start synthesizing this language's fillers in the background (idempotent)."""
    language = "tamil" if language == "tamil" else "english"
    if not _provider_available(language):
        return
    key = _key(language)
    task = _building.get(key)
    if task is None or (task.done() and not ready(language)):
        _building[key] = asyncio.get_running_loop().create_task(_build(language))


def ready(language: str) -> bool:
    lang, voice, speed = _key(language)
    return any((lang, voice, speed, text) in _cache for text in FILLERS.get(language, ()))


def next_filler(language: str) -> Optional[List[bytes]]:
    """The next cached filler for this language (rotating), or None if not ready yet."""
    language = "tamil" if language == "tamil" else "english"
    lang, voice, speed = _key(language)
    texts = [t for t in FILLERS.get(language, ()) if (lang, voice, speed, t) in _cache]
    if not texts:
        return None
    cycle = _rotation.setdefault(language, itertools.cycle(range(len(FILLERS[language]))))
    for _ in range(len(FILLERS[language])):
        text = FILLERS[language][next(cycle)]
        if text in texts:
            return _cache[(lang, voice, speed, text)]
    return None


# Call 303: "Sir, okay, thank you" got "சரி, பார்க்கிறேன்." and then the goodbye.
# A caller who is thanking/closing is not waiting on a lookup.
#
# 19 Nov 2026: these used to be substring checks, so "ok " matched "book a
# demo", "done"/"பை" matched inside longer words, and those real questions
# got no filler. Single words now match whole words only; phrases match as
# whole-word sequences.
_CLOSING_WORDS = frozenset((
    "thank", "thanks", "bye", "okay", "ok", "done",
    "நன்றி", "பை", "போதும்", "வேண்டாம்", "வேணாம்", "ஓகே", "ஓக்கே",
))
_CLOSING_PHRASES = ("that's all", "no need", "தேவை இல்லை", "சரி சரி")
# A closing word inside a longer turn ("okay, so what is the fee for the
# course") is not a goodbye; it only counts in a short turn or at the end.
_SHORT_TURN_WORDS = 4
_PUNCTUATION = ".,!?;:\"'()…"


def _words(text: str) -> list:
    # str.split, not a \w regex: Tamil vowel signs are not \w in Python.
    return [w for w in (t.strip(_PUNCTUATION) for t in text.lower().split()) if w]


def _is_closing(words: list) -> bool:
    joined = f" {' '.join(words)} "
    has_closing = any(w in _CLOSING_WORDS for w in words) or any(
        f" {phrase} " in joined for phrase in _CLOSING_PHRASES
    )
    if not has_closing:
        return False
    if len(words) <= _SHORT_TURN_WORDS:
        return True
    tail = words[-2:]
    return any(w in _CLOSING_WORDS for w in tail) or any(
        joined.rstrip().endswith(f" {phrase}") for phrase in _CLOSING_PHRASES
    )


def wants_filler(caller_text: str, *, ending: bool, intent: str) -> bool:
    """Only for real questions/requests that need a looked-up answer."""
    if ending or intent in {"stop", "end_call", "not_interested", "acknowledgement", "repeat"}:
        return False
    text = caller_text or ""
    asked = "?" in text
    words = _words(text)
    if not asked and _is_closing(words):
        return False
    return len(words) >= MIN_CALLER_WORDS or asked
