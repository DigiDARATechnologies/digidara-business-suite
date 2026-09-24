import logging
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
import openai
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from database import get_db
from embeddings import EMBEDDING_MODEL, EmbeddingsNotConfigured, embed_texts
from models import KnowledgeChunk
from pdf_extract import PdfExtractionError, extract_pdf_text
from routers.agents import _get_owned_agent
from text_chunking import chunk_text

router = APIRouter(prefix="/api/agents/{agent_id}/knowledge", tags=["knowledge"])
logger = logging.getLogger("digidara.knowledge")

# Mirrors agents.py's _AVATAR_MAX_BYTES pattern -- knowledge documents are
# reasonably larger than an avatar image, but still bounded so one upload
# can't exhaust memory, chunking time, or OpenAI embedding spend.
MAX_FILE_BYTES = int(os.environ.get("KNOWLEDGE_MAX_FILE_BYTES", 10 * 1024 * 1024))  # 10 MB
MAX_TEXT_CHARS = int(os.environ.get("KNOWLEDGE_MAX_TEXT_CHARS", 200_000))
MAX_CHUNKS_PER_UPLOAD = int(os.environ.get("KNOWLEDGE_MAX_CHUNKS_PER_UPLOAD", 500))
# Caps a tenant's TOTAL accumulated chunks across every agent and every
# upload, not just this one -- otherwise many uploads each just under the
# per-upload limit still grow storage/embedding spend without bound over
# time, and a tenant can have up to 4 agents (one per channel) all sharing
# this budget.
MAX_CHUNKS_PER_TENANT = int(os.environ.get("KNOWLEDGE_MAX_CHUNKS_PER_TENANT", 2000))


class KnowledgeSourceOut(BaseModel):
    source_name: str
    chunk_count: int


class KnowledgeUploadOut(BaseModel):
    source_name: str
    chunks_created: int


def _read_upload_bounded(file: UploadFile, max_bytes: int) -> bytes:
    """Read at most max_bytes(+1) from the upload in fixed-size pieces.
    file.file.read() with no argument would buffer an attacker-supplied
    huge file fully into memory before any size check ever gets to run --
    this aborts as soon as the limit is crossed instead.
    """
    pieces: list[bytes] = []
    total = 0
    while True:
        piece = file.file.read(64 * 1024)
        if not piece:
            break
        pieces.append(piece)
        total += len(piece)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File is too large. The limit is {max_bytes // (1024 * 1024)} MB.",
            )
    return b"".join(pieces)


def _extract_text(file: UploadFile | None, pasted_text: str | None) -> str:
    if file is not None:
        raw = _read_upload_bounded(file, MAX_FILE_BYTES)
        is_pdf = (file.content_type == "application/pdf") or file.filename.lower().endswith(".pdf")
        if is_pdf:
            try:
                return extract_pdf_text(raw)
            except PdfExtractionError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file type. Upload a PDF or a plain text file.",
            ) from exc
    if pasted_text is not None and pasted_text.strip():
        if len(pasted_text) > MAX_TEXT_CHARS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Pasted text is too long. The limit is {MAX_TEXT_CHARS:,} characters.",
            )
        return pasted_text
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide either a file or pasted text.")


@router.get("", response_model=list[KnowledgeSourceOut])
def list_knowledge_sources(
    agent_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> list[KnowledgeSourceOut]:
    agent = _get_owned_agent(db, user, agent_id)
    rows = db.execute(
        select(KnowledgeChunk.source_name, func.count(KnowledgeChunk.id))
        .where(KnowledgeChunk.agent_id == agent.id, KnowledgeChunk.tenant_id == user.tenant_id)
        .group_by(KnowledgeChunk.source_name)
    ).all()
    return [KnowledgeSourceOut(source_name=name, chunk_count=count) for name, count in rows]


@router.post("", response_model=KnowledgeUploadOut, status_code=status.HTTP_201_CREATED)
def upload_knowledge(
    agent_id: str,
    file: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
    source_name: str | None = Form(default=None),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> KnowledgeUploadOut:
    agent = _get_owned_agent(db, user, agent_id)

    extracted = _extract_text(file, text)
    resolved_source_name = source_name or (file.filename if file is not None else "Pasted text")

    chunks = chunk_text(extracted)
    if not chunks:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No extractable text found.")
    if len(chunks) > MAX_CHUNKS_PER_UPLOAD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"This document is too large ({len(chunks)} chunks; the limit per upload is "
                f"{MAX_CHUNKS_PER_UPLOAD}). Split it into smaller uploads."
            ),
        )

    existing_count = db.scalar(
        select(func.count(KnowledgeChunk.id)).where(KnowledgeChunk.tenant_id == user.tenant_id)
    ) or 0
    if existing_count + len(chunks) > MAX_CHUNKS_PER_TENANT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Your knowledge base is at its limit ({existing_count}/{MAX_CHUNKS_PER_TENANT} chunks across "
                "all agents). Remove an existing source before adding more."
            ),
        )

    try:
        vectors = embed_texts(chunks)
    except EmbeddingsNotConfigured as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except openai.AuthenticationError as exc:
        logger.error("OpenAI authentication error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Embedding provider authentication failed. Check OPENAI_API_KEY in .env.",
        ) from exc
    except openai.RateLimitError as exc:
        logger.warning("OpenAI rate limit / quota error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding provider rate limit or quota exceeded.",
        ) from exc
    except Exception as exc:  # other network/SDK errors
        logger.error("Embedding request failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not generate embeddings right now. Try again shortly.",
        ) from exc

    for chunk, vector in zip(chunks, vectors):
        db.add(
            KnowledgeChunk(
                agent_id=agent.id,
                tenant_id=user.tenant_id,
                source_name=resolved_source_name,
                text=chunk,
                embedding=vector,
                embedding_model=EMBEDDING_MODEL,
            )
        )
    db.commit()

    return KnowledgeUploadOut(source_name=resolved_source_name, chunks_created=len(chunks))


@router.delete("/{source_name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowledge_source(
    agent_id: str,
    source_name: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> None:
    agent = _get_owned_agent(db, user, agent_id)
    db.query(KnowledgeChunk).filter(
        KnowledgeChunk.agent_id == agent.id,
        KnowledgeChunk.tenant_id == user.tenant_id,
        KnowledgeChunk.source_name == source_name,
    ).delete()
    db.commit()
