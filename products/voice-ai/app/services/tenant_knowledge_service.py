"""Tenant-scoped knowledge base content for the live call path.

Each tenant's own uploaded documents are chunked and stored in
`knowledge_chunks`, keyed by (tenant_id, lang). This is the durable
source of truth the in-memory BM25 index used on live calls
(`app.livekit_agent.memory_kb`) rebuilds from — the index itself is a
disposable, rebuildable cache, never the source of truth.

Separate from `app.services.rag_service` (ChromaDB), which backs the
dashboard chat/Playground assistant and is not read by the live call path.
"""

from __future__ import annotations

import io
import json
from typing import Any, Optional

from app.livekit_agent.memory_kb import invalidate_tenant_index
from app.services.rag_service import chunk_text

SUPPORTED_UPLOAD_EXTENSIONS = (".pdf", ".docx", ".txt")


def extract_text_from_file(filename: str, content: bytes) -> str:
    """Extracts plain text from an uploaded .pdf, .docx, or .txt file.

    Raises ValueError for anything else — callers should surface that as a
    422, not a 500.
    """
    lowered = (filename or "").lower()
    if lowered.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if lowered.endswith(".docx"):
        from docx import Document

        document = Document(io.BytesIO(content))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    if lowered.endswith(".txt"):
        return content.decode("utf-8", errors="ignore")
    raise ValueError(
        f"Unsupported file type for {filename!r}; supported: {', '.join(SUPPORTED_UPLOAD_EXTENSIONS)}"
    )


def add_document(
    db, tenant_id: int, *, lang: str, collection: str, doc_id: str,
    text: str, metadata: Optional[dict] = None, campaign_id: Optional[int] = None,
) -> int:
    """Chunks and upserts a document into a tenant's own knowledge
    base. Replaces any existing chunks for the same doc_id (so re-posting
    the same doc_id updates its content). Returns the number of chunks
    written.

    `campaign_id` None shares the document with every call; a campaign id
    limits it to that campaign's calls (see memory_kb._for_campaign)."""
    chunks = chunk_text(text)
    metadata_json = json.dumps(metadata or {}, default=str)

    cursor = db.cursor()
    cursor.execute(
        "DELETE FROM knowledge_chunks WHERE tenant_id=%s AND doc_id=%s",
        (tenant_id, doc_id),
    )
    for index, chunk in enumerate(chunks):
        cursor.execute(
            """INSERT INTO knowledge_chunks
                   (tenant_id, lang, collection, doc_id, chunk_index, chunk_text, metadata_json, campaign_id)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (tenant_id, lang, collection, doc_id, index, chunk, metadata_json, campaign_id),
        )
    db.commit()
    # Both languages: Tamil calls also read English-only uploads.
    invalidate_tenant_index(tenant_id)
    return len(chunks)


def delete_document(db, tenant_id: int, doc_id: str) -> bool:
    """Deletes every chunk of one of a tenant's own documents."""
    cursor = db.cursor()
    cursor.execute(
        "SELECT DISTINCT lang FROM knowledge_chunks WHERE tenant_id=%s AND doc_id=%s",
        (tenant_id, doc_id),
    )
    langs = [row["lang"] for row in cursor.fetchall()]
    if not langs:
        return False
    cursor.execute(
        "DELETE FROM knowledge_chunks WHERE tenant_id=%s AND doc_id=%s",
        (tenant_id, doc_id),
    )
    db.commit()
    invalidate_tenant_index(tenant_id)  # Tamil calls also read English uploads
    return True


def list_synonyms(db, tenant_id: int) -> list[dict[str, Any]]:
    """A tenant's own search synonyms (see `memory_kb._tenant_synonyms`)."""
    cursor = db.cursor()
    cursor.execute(
        """SELECT id, lang, term, expansion FROM tenant_synonyms
           WHERE tenant_id=%s ORDER BY term, lang""",
        (tenant_id,),
    )
    return list(cursor.fetchall())


def upsert_synonym(db, tenant_id: int, *, term: str, expansion: str, lang: str = "any") -> None:
    """Adds or replaces one synonym rule for a tenant and refreshes its cache.

    `term` is matched as a lower-cased substring of the caller's words (so a
    stem like "ஆஃபர்" also catches "ஆஃபர்லாம்"); `expansion` is the extra words
    the tenant's documents actually use.
    """
    cursor = db.cursor()
    cursor.execute(
        """INSERT INTO tenant_synonyms (tenant_id, lang, term, expansion)
           VALUES (%s,%s,%s,%s)
           ON DUPLICATE KEY UPDATE expansion=VALUES(expansion)""",
        (tenant_id, lang, term.strip().lower(), expansion.strip()),
    )
    db.commit()
    invalidate_tenant_index(tenant_id)


def delete_synonym(db, tenant_id: int, synonym_id: int) -> bool:
    cursor = db.cursor()
    cursor.execute(
        "DELETE FROM tenant_synonyms WHERE tenant_id=%s AND id=%s",
        (tenant_id, synonym_id),
    )
    deleted = cursor.rowcount > 0
    db.commit()
    if deleted:
        invalidate_tenant_index(tenant_id)
    return deleted


def list_documents(db, tenant_id: int) -> list[dict[str, Any]]:
    """Lists a tenant's own uploaded documents (one row per doc_id,
    not per chunk)."""
    cursor = db.cursor()
    cursor.execute(
        """SELECT doc_id, lang, collection, campaign_id,
                  COUNT(*) AS chunk_count, MAX(updated_at) AS updated_at
           FROM knowledge_chunks WHERE tenant_id=%s
           GROUP BY doc_id, lang, collection, campaign_id
           ORDER BY updated_at DESC""",
        (tenant_id,),
    )
    return list(cursor.fetchall())
