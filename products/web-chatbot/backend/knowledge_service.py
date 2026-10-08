"""Choose which knowledge goes in front of the model for one reply.

Two modes:

* **full_context** -- if the agent's whole knowledge (own + tenant-shared
  sources) is small (<= KB_FULL_CONTEXT_MAX_TOKENS, default 6000 tokens), skip
  vector search and give the model ALL of it, grouped by source in document
  order. Nothing can be "not retrieved" because nothing is filtered out.
* **retrieval** -- for larger knowledge: a cheap LLM rewrites the latest message
  into ONE standalone query (ignoring an old topic when the topic changes), both
  the raw message and the rewritten query are embedded, each chunk keeps its best
  similarity, a light keyword boost is added, and the top-k are returned. If
  nothing clears MIN_RELEVANCE_SCORE but something clears a low floor, the best
  ones are still returned rather than an empty list.

Isolation: only chunks of the agent's own tenant, and only the agent's own
chunks plus that tenant's `is_shared` chunks.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
from dataclasses import dataclass, field

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ai_client import ChatUsage, rewrite_query
from embeddings import cosine_similarity, embed_texts
from models import Agent, KnowledgeChunk

logger = logging.getLogger("digidara.knowledge")

TOP_K_CHUNKS = int(os.environ.get("TOP_K_CHUNKS", 6))
MIN_RELEVANCE_SCORE = float(os.environ.get("MIN_RELEVANCE_SCORE", 0.22))
# Below this nothing is considered even weakly related.
RELEVANCE_FLOOR = float(os.environ.get("RELEVANCE_FLOOR", 0.15))
KB_FULL_CONTEXT_MAX_TOKENS = int(os.environ.get("KB_FULL_CONTEXT_MAX_TOKENS", 6000))
KEYWORD_BOOST_MAX = 0.12

_WORD_RE = re.compile(r"[a-z0-9]{3,}")
_STOPWORDS = {
    "the", "and", "for", "are", "you", "your", "what", "whats", "how", "much", "does", "with", "have", "has",
    "can", "this", "that", "about", "from", "any", "our", "would", "will", "who", "when", "where", "which",
    "there", "their", "them", "they", "please", "tell", "give", "need", "want", "get", "also", "its", "not",
}


@dataclass
class KnowledgeContext:
    mode: str = "none"  # "full_context" | "retrieval" | "none"
    chunks: list[KnowledgeChunk] = field(default_factory=list)
    raw_query: str = ""
    rewritten_query: str = ""
    scores: dict[str, float] = field(default_factory=dict)
    usages: list[ChatUsage] = field(default_factory=list)  # LLM calls made here (billed by the engine)

    @property
    def chunk_ids(self) -> list[str]:
        return [c.id for c in self.chunks]


def estimate_tokens(text: str) -> int:
    """Cheap token estimate (~3.6 chars/token across English + Indian-language romanisation)."""
    return max(1, int(len(text) / 3.6))


def load_chunks(db: Session, agent: Agent) -> list[KnowledgeChunk]:
    """All knowledge this agent may use, in a stable document-friendly order:
    its own sources first, then shared sources from the tenant's other agents;
    within a source, original chunk order."""
    rows = list(
        db.scalars(
            select(KnowledgeChunk).where(
                KnowledgeChunk.tenant_id == agent.tenant_id,
                or_(KnowledgeChunk.agent_id == agent.id, KnowledgeChunk.is_shared.is_(True)),
            )
        )
    )
    rows.sort(key=lambda c: (c.agent_id != agent.id, c.source_name.lower(), c.chunk_index, c.id))
    return rows


def knowledge_key(chunks: list[KnowledgeChunk]) -> str:
    """Fingerprint of the knowledge text (changes whenever it does)."""
    digest = hashlib.sha1()
    for part in sorted(hashlib.sha1(c.text.encode("utf-8")).hexdigest() for c in chunks):
        digest.update(part.encode())
    return digest.hexdigest()


def _keywords(text: str) -> set[str]:
    return {w for w in _WORD_RE.findall(text.lower()) if w not in _STOPWORDS}


def _keyword_boost(query_words: set[str], chunk_text: str) -> float:
    if not query_words:
        return 0.0
    overlap = len(query_words & _keywords(chunk_text))
    return min(KEYWORD_BOOST_MAX, KEYWORD_BOOST_MAX * overlap / max(len(query_words), 1) * 2)


def select_knowledge(
    db: Session,
    agent: Agent,
    message: str,
    recent_history: list[dict],
    *,
    chunks: list[KnowledgeChunk] | None = None,
) -> KnowledgeContext:
    """`recent_history` = earlier turns (role/content dicts), NOT including `message`."""
    all_chunks = chunks if chunks is not None else load_chunks(db, agent)
    ctx = KnowledgeContext(raw_query=message)
    if not all_chunks:
        return ctx

    total_tokens = sum(estimate_tokens(c.text) for c in all_chunks)
    if total_tokens <= KB_FULL_CONTEXT_MAX_TOKENS:
        ctx.mode = "full_context"
        ctx.chunks = all_chunks
        return ctx

    ctx.mode = "retrieval"
    ctx.rewritten_query = message
    try:
        rewritten, usage = rewrite_query(recent_history[-4:], message)
        ctx.usages.append(usage)
        if rewritten:
            ctx.rewritten_query = rewritten
    except Exception as exc:  # noqa: BLE001 -- fall back to the raw message only
        logger.warning("Query rewrite failed, using the raw message: %s", exc)

    queries = [message] if ctx.rewritten_query == message else [message, ctx.rewritten_query]
    try:
        query_vectors = embed_texts(queries)
    except Exception as exc:  # noqa: BLE001
        logger.error("Embedding request failed during retrieval (keyword-only fallback): %s", exc)
        query_vectors = []

    query_words = _keywords(" ".join(queries))
    keyword_only = not query_vectors  # embeddings unavailable: rank by word overlap alone
    scored: list[tuple[KnowledgeChunk, float]] = []
    stale = 0
    for chunk in all_chunks:
        sim = 0.0
        if keyword_only:
            overlap = len(query_words & _keywords(chunk.text))
            scored.append((chunk, overlap / max(len(query_words), 1)))
            continue
        if query_vectors:
            usable = [v for v in query_vectors if len(v) == len(chunk.embedding)]
            if not usable:
                stale += 1
            else:
                sim = max(cosine_similarity(v, chunk.embedding) for v in usable)
        scored.append((chunk, sim + _keyword_boost(query_words, chunk.text)))
    if stale:
        logger.warning(
            "Skipped vector scoring for %d stale-embedding chunk(s) of agent %s; run scripts/reindex_knowledge.py",
            stale, agent.id,
        )

    scored.sort(key=lambda item: item[1], reverse=True)
    ctx.scores = {c.id: round(s, 4) for c, s in scored[: max(TOP_K_CHUNKS * 2, 10)]}
    if keyword_only:
        strong = [(c, s) for c, s in scored[:TOP_K_CHUNKS] if s > 0]
    else:
        strong = [(c, s) for c, s in scored[:TOP_K_CHUNKS] if s >= MIN_RELEVANCE_SCORE]
        if not strong:
            strong = [(c, s) for c, s in scored[:TOP_K_CHUNKS] if s >= RELEVANCE_FLOOR]
    # Present in document order so related chunks read naturally.
    selected = [c for c, _ in strong]
    selected.sort(key=lambda c: (c.agent_id != agent.id, c.source_name.lower(), c.chunk_index, c.id))
    ctx.chunks = selected
    return ctx


def render_knowledge(chunks: list[KnowledgeChunk]) -> str:
    """Chunks grouped by source, original order, as one text block."""
    parts: list[str] = []
    current: str | None = None
    for chunk in chunks:
        if chunk.source_name != current:
            current = chunk.source_name
            parts.append(f"[Source: {current}]")
        parts.append(chunk.text.strip())
    return "\n\n".join(parts)
