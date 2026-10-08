"""Split a knowledge document into chunks for embedding / prompting.

Design goals (each fixes a real retrieval failure):

* **Every chunk carries its section heading.** Splitting "7. CANCELLATION AND
  REFUND POLICY" from the "International packages:" rules below it used to leave
  a chunk of refund percentages that never mentions "cancellation", so it could
  not be found for a cancellation question. The heading is now part of the chunk
  text (so it is embedded and shown to the model).
* **Sub-blocks stay under their heading.** A section that fits in ~220 words
  (e.g. "Domestic packages: ... International packages: ...") is ONE chunk.
* Longer sections are packed block-by-block (still repeating the heading), and a
  single oversized block falls back to a sliding word window with overlap.
* Documents with no headings behave as before: paragraphs / divider lines, small
  paragraphs merged together.
"""
import re

DEFAULT_CHUNK_WORDS = 220
DEFAULT_OVERLAP_WORDS = 40
# Chunks smaller than this get merged into a neighbour rather than embedded on
# their own -- a lone "A: Yes." or a bare heading makes a useless embedding.
MIN_BLOCK_WORDS = 30

_DIVIDER_RE = re.compile(r"^[ \t]*[-=_]{3,}[ \t]*$")
_MD_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(\S.*)$")
_NUMBERED_RE = re.compile(r"^\s{0,3}\d+(?:\.\d+)*[.)]?\s+\S")
_SENTENCE_END_RE = re.compile(r"[.;,!?]$")


def _upper_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum(1 for c in letters if c.isupper()) / len(letters) if letters else 0.0


def _heading_of(line: str) -> str | None:
    """The heading text if `line` is a section heading, else None."""
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return None
    md = _MD_HEADING_RE.match(line)
    if md:
        return md.group(1).strip()
    if _SENTENCE_END_RE.search(stripped):
        return None
    if _NUMBERED_RE.match(line):
        # "7. CANCELLATION AND REFUND POLICY", "4.5 MALDIVES LUXURY ESCAPE - 3 Nights / 4 Days".
        # A numbered *list item* ("1. Understand what the traveler wants.") ends
        # with a period or is mostly lowercase prose, so it fails these checks.
        title = re.sub(r"^\s*\d+(?:\.\d+)*[.)]?\s+", "", stripped)
        # Judge the title proper, ignoring a trailing " - details" or "(notes)".
        lead = re.split(r"\s+-\s+|\s*\(", title)[0]
        if _upper_ratio(lead) >= 0.6:
            return stripped
        return None
    if len([c for c in stripped if c.isalpha()]) >= 4 and _upper_ratio(stripped) >= 0.8 and ":" not in stripped[-2:]:
        return stripped  # ALL-CAPS title line
    return None


def _words(text: str) -> int:
    return len(text.split())


def _split_sections(text: str) -> list[tuple[str | None, list[str]]]:
    """[(heading or None, [paragraph blocks])] in document order."""
    sections: list[tuple[str | None, list[list[str]]]] = [(None, [[]])]
    for raw in text.splitlines():
        if _DIVIDER_RE.match(raw):
            sections[-1][1].append([])  # a divider is just a paragraph break
            continue
        heading = _heading_of(raw)
        if heading is not None:
            sections.append((heading, [[]]))
            continue
        if not raw.strip():
            if sections[-1][1][-1]:
                sections[-1][1].append([])
            continue
        sections[-1][1][-1].append(raw.rstrip())
    out: list[tuple[str | None, list[str]]] = []
    for heading, paragraphs in sections:
        blocks = ["\n".join(p).strip() for p in paragraphs if p]
        if heading is not None or blocks:
            out.append((heading, blocks))
    return out


def _window(words: list[str], size: int, overlap: int) -> list[str]:
    pieces: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + size, len(words))
        pieces.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap
    return pieces


def _chunks_for_section(heading: str | None, blocks: list[str], chunk_words: int, overlap_words: int) -> list[str]:
    prefix = f"{heading}\n" if heading else ""
    head_words = _words(prefix)
    body_words = sum(_words(b) for b in blocks)
    if head_words + body_words <= chunk_words:
        body = "\n\n".join(blocks)
        return [f"{prefix}{body}".strip()] if (prefix or body) else []

    chunks: list[str] = []
    group: list[str] = []
    group_words = head_words

    def flush() -> None:
        nonlocal group, group_words
        if group:
            chunks.append(prefix + "\n\n".join(group))
        group, group_words = [], head_words

    for block in blocks:
        bw = _words(block)
        if head_words + bw > chunk_words:
            flush()
            for piece in _window(block.split(), max(chunk_words - head_words, 1), overlap_words):
                chunks.append(f"{prefix}{piece}")
            continue
        if group_words + bw > chunk_words:
            flush()
        group.append(block)
        group_words += bw
    flush()
    return chunks


_PARA = "\n\n"


def _merge_tiny_sections(per_section: list[list[str]], min_words: int) -> list[str]:
    """Join neighbouring whole-section chunks until each reaches `min_words`.
    Pieces of an oversized section (windows) are never merged -- they are
    already deliberate sizes."""
    out: list[str] = []
    buffer = ""
    for chunks in per_section:
        if not chunks:
            continue
        if len(chunks) > 1:
            if buffer:
                chunks = [buffer + _PARA + chunks[0], *chunks[1:]]
                buffer = ""
            out.extend(chunks)
            continue
        buffer = buffer + _PARA + chunks[0] if buffer else chunks[0]
        if _words(buffer) >= min_words:
            out.append(buffer)
            buffer = ""
    if buffer:
        if out:
            out[-1] = out[-1] + _PARA + buffer
        else:
            out.append(buffer)
    return out


def chunk_text(text: str, chunk_words: int = DEFAULT_CHUNK_WORDS, overlap_words: int = DEFAULT_OVERLAP_WORDS) -> list[str]:
    text = text.strip()
    if not text:
        return []
    per_section = [
        [c for c in _chunks_for_section(heading, blocks, chunk_words, overlap_words) if c.strip()]
        for heading, blocks in _split_sections(text)
    ]
    return _merge_tiny_sections(per_section, MIN_BLOCK_WORDS) or [text]
