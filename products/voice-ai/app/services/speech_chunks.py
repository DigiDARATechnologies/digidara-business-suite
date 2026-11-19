"""Split streamed reply text into pieces the voice can start speaking.

19 Nov 2026 (latency): the reply's voice could not start until the first
full stop, or a comma after 65+ characters. Tamil replies often run long
before either, so the caller sat in silence while text was already there.
The first piece of each reply now goes out at a comma after ~40 characters,
or at a word boundary once ~80 characters have arrived with no punctuation.
Later pieces still wait for whole sentences (better intonation).
"""
import re

from app.services.realtime_turns import bounded_int_env
from app.services.sarvam_tts_service import extract_complete_sentences

FIRST_CHUNK_MIN_WORDS = 5


def first_chunk_min_chars() -> int:
    return bounded_int_env("TTS_FIRST_CHUNK_MIN_CHARS", 40, 20, 200)


def first_chunk_force_chars() -> int:
    return bounded_int_env("TTS_FIRST_CHUNK_FORCE_CHARS", 80, 40, 400)


def _speakable_clause(clause: str, min_chars: int) -> bool:
    # A useful clause, not an acknowledgement, phone number or amount.
    return (
        len(clause) >= min_chars
        and len(clause.split()) >= FIRST_CHUNK_MIN_WORDS
        and not re.search(r"\d", clause)
    )


def extract_speech_chunks(buffer: str, first_chunk: bool = False):
    sentences, remainder = extract_complete_sentences(buffer)
    if sentences or not first_chunk:
        return sentences, remainder
    min_chars = first_chunk_min_chars()
    for match in re.finditer(r"[,;:]\s+", remainder):
        clause = remainder[:match.start()].strip()
        if _speakable_clause(clause, min_chars):
            return [clause + "."], remainder[match.end():]
    # No usable punctuation yet but plenty of text: start on a word boundary.
    # The last word may still be streaming, so cut before it. Never cut
    # anything holding digits (a number split across two pieces is misread).
    if len(remainder) >= first_chunk_force_chars() and not re.search(r"\d", remainder):
        cut = remainder.rstrip().rfind(" ")
        head = remainder[:cut].strip() if cut > 0 else ""
        if _speakable_clause(head, min_chars):
            return [head], remainder[cut:].lstrip()
    return [], remainder
