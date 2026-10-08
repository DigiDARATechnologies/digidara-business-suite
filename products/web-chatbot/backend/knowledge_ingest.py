"""Writing knowledge: replace-by-source, stored source text, reindexing, starter questions.

Re-uploading a source with the same `source_name` REPLACES its chunks (instead
of piling duplicates on top). The original text is kept in `knowledge_sources`
so everything can be re-chunked / re-embedded later (`reindex_agent`) without the
owner uploading the file again.
"""
from __future__ import annotations

import logging

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ai_client import generate_starter_questions
from embeddings import EMBEDDING_MODEL, embed_texts
from knowledge_service import knowledge_key, load_chunks, render_knowledge
from models import Agent, KnowledgeChunk, KnowledgeSource
from text_chunking import chunk_text

logger = logging.getLogger("digidara.knowledge")


def replace_source(
    db: Session,
    agent: Agent,
    source_name: str,
    text: str,
    chunks: list[str],
    vectors: list[list[float]],
    *,
    is_shared: bool = False,
) -> int:
    """Atomically swap a source's chunks (and stored text). Caller commits."""
    db.execute(
        delete(KnowledgeChunk).where(
            KnowledgeChunk.agent_id == agent.id,
            KnowledgeChunk.tenant_id == agent.tenant_id,
            KnowledgeChunk.source_name == source_name,
        )
    )
    for index, (chunk, vector) in enumerate(zip(chunks, vectors)):
        db.add(
            KnowledgeChunk(
                agent_id=agent.id,
                tenant_id=agent.tenant_id,
                source_name=source_name,
                text=chunk,
                embedding=vector,
                embedding_model=EMBEDDING_MODEL,
                chunk_index=index,
                is_shared=is_shared,
            )
        )
    source = db.scalar(
        select(KnowledgeSource).where(KnowledgeSource.agent_id == agent.id, KnowledgeSource.source_name == source_name)
    )
    if source is None:
        db.add(KnowledgeSource(tenant_id=agent.tenant_id, agent_id=agent.id, source_name=source_name, text=text, is_shared=is_shared))
    else:
        source.text = text
        source.is_shared = is_shared
    return len(chunks)


def ingest_source(db: Session, agent: Agent, source_name: str, text: str, *, is_shared: bool = False) -> int:
    """Chunk + embed + replace in one call (reindexing, eval, scripts)."""
    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("No extractable text found.")
    count = replace_source(db, agent, source_name, text, chunks, embed_texts(chunks), is_shared=is_shared)
    db.commit()
    return count


def source_text(db: Session, agent: Agent, source_name: str) -> str | None:
    """The stored original text, or -- for sources uploaded before it was kept --
    a best-effort reconstruction from the existing chunks."""
    stored = db.scalar(
        select(KnowledgeSource).where(KnowledgeSource.agent_id == agent.id, KnowledgeSource.source_name == source_name)
    )
    if stored is not None:
        return stored.text
    rows = list(
        db.scalars(
            select(KnowledgeChunk).where(
                KnowledgeChunk.agent_id == agent.id,
                KnowledgeChunk.tenant_id == agent.tenant_id,
                KnowledgeChunk.source_name == source_name,
            )
        )
    )
    if not rows:
        return None
    rows.sort(key=lambda c: (c.chunk_index, c.id))
    return "\n\n".join(c.text for c in rows)


def reindex_agent(db: Session, agent: Agent) -> dict[str, int]:
    """Re-chunk and re-embed every source of this agent from its stored text."""
    names = sorted({n for (n,) in db.execute(
        select(KnowledgeChunk.source_name).where(KnowledgeChunk.agent_id == agent.id, KnowledgeChunk.tenant_id == agent.tenant_id).distinct()
    )})
    results: dict[str, int] = {}
    for name in names:
        text = source_text(db, agent, name)
        if not text:
            continue
        shared = bool(db.scalar(
            select(KnowledgeChunk.is_shared).where(
                KnowledgeChunk.agent_id == agent.id, KnowledgeChunk.source_name == name
            ).limit(1)
        ))
        results[name] = ingest_source(db, agent, name, text, is_shared=shared)
    refresh_starter_questions(db, agent)
    return results


def refresh_starter_questions(db: Session, agent: Agent) -> list[str] | None:
    """(Re)generate the widget's starter questions from the agent's knowledge,
    unless the owner wrote their own. Skipped when the knowledge is unchanged.
    Best effort -- a failure just leaves the previous questions in place.

    Note: this one-off helper call (~300 tokens) is a platform cost and is not
    deducted from the tenant's balance (there is no conversation to bill it to).
    """
    if agent.quick_questions:
        return None
    chunks = load_chunks(db, agent)
    if not chunks:
        agent.generated_quick_questions = None
        agent.generated_quick_questions_key = None
        db.commit()
        return None
    key = knowledge_key(chunks)
    if agent.generated_quick_questions and agent.generated_quick_questions_key == key:
        return list(agent.generated_quick_questions)
    try:
        questions, _usage = generate_starter_questions(render_knowledge(chunks))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Starter question generation failed for agent %s: %s", agent.id, exc)
        return None
    if questions:
        agent.generated_quick_questions = questions
        agent.generated_quick_questions_key = key
        db.commit()
    return questions or None
