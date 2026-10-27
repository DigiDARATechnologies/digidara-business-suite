"""Bounded first-clause flushing for streamed external speech providers."""
import re
from app.services.sarvam_tts_service import extract_complete_sentences

def extract_speech_chunks(buffer: str, first_chunk: bool = False):
    sentences, remainder = extract_complete_sentences(buffer)
    if sentences or not first_chunk:
        return sentences, remainder
    for match in re.finditer(r"[,;:]\s+", remainder):
        clause = remainder[:match.start()].strip()
        # A useful clause, not an acknowledgement, phone number or amount.
        if len(clause) >= 65 and len(clause.split()) >= 8 and not re.search(r"\d", clause):
            return [clause + "."], remainder[match.end():]
    return [], remainder
