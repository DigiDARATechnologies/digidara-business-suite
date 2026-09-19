import re

DEFAULT_CHUNK_WORDS = 220
DEFAULT_OVERLAP_WORDS = 40
# Blocks smaller than this get merged into a neighbor rather than embedded
# on their own — a lone "A: Yes." fragment makes for a useless, noisy
# embedding.
MIN_BLOCK_WORDS = 30

# Knowledge files tend to separate distinct topics/Q&A pairs with a blank
# line or a divider line (---- or ====). Splitting on those first keeps each
# chunk semantically coherent, instead of a blind word-count window cutting
# straight through unrelated topics and diluting the embedding.
_BOUNDARY_RE = re.compile(r"\n[ \t]*(?:[-=_]{3,})[ \t]*\n|\n\s*\n+")
_LEADING_TRAILING_RULE_RE = re.compile(r"^[ \t]*[-=_]{3,}[ \t]*\n?|\n?[ \t]*[-=_]{3,}[ \t]*$")


def _split_on_boundaries(text: str) -> list[str]:
    blocks = []
    for block in _BOUNDARY_RE.split(text):
        # A divider line right at the start/end of a block survives the
        # split when it wasn't flanked by blank lines — strip it so it
        # doesn't pollute the embedding or waste tokens in the prompt.
        block = _LEADING_TRAILING_RULE_RE.sub("", block).strip()
        if block:
            blocks.append(block)
    return blocks


def _merge_small_blocks(blocks: list[str], min_words: int) -> list[str]:
    merged: list[str] = []
    buffer = ""
    for block in blocks:
        buffer = f"{buffer}\n\n{block}" if buffer else block
        if len(buffer.split()) >= min_words:
            merged.append(buffer)
            buffer = ""
    if buffer:
        if merged:
            merged[-1] = f"{merged[-1]}\n\n{buffer}"
        else:
            merged.append(buffer)
    return merged


def chunk_text(text: str, chunk_words: int = DEFAULT_CHUNK_WORDS, overlap_words: int = DEFAULT_OVERLAP_WORDS) -> list[str]:
    text = text.strip()
    if not text:
        return []

    blocks = _merge_small_blocks(_split_on_boundaries(text), MIN_BLOCK_WORDS) or [text]

    chunks: list[str] = []
    for block in blocks:
        words = block.split()
        if len(words) <= chunk_words:
            chunks.append(block)
            continue
        # A block bigger than the target size (e.g. a long blog section)
        # still needs the sliding word-count window as a fallback.
        start = 0
        while start < len(words):
            end = min(start + chunk_words, len(words))
            chunks.append(" ".join(words[start:end]))
            if end == len(words):
                break
            start = end - overlap_words
    return chunks
