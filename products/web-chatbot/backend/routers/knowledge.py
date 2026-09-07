import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
import openai
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from database import get_db
from embeddings import EMBEDDING_MODEL, EmbeddingsNotConfigured, embed_texts
from models import KnowledgeChunk
from pdf_extract import extract_pdf_text
from routers.agents import _get_owned_agent
from text_chunking import chunk_text

router = APIRouter(prefix="/api/agents/{agent_id}/knowledge", tags=["knowledge"])
logger = logging.getLogger("digidara.knowledge")


class KnowledgeSourceOut(BaseModel):
    source_name: str
    chunk_count: int


class KnowledgeUploadOut(BaseModel):
    source_name: str
    chunks_created: int


def _extract_text(file: UploadFile | None, pasted_text: str | None) -> str:
    if file is not None:
        raw = file.file.read()
        is_pdf = (file.content_type == "application/pdf") or file.filename.lower().endswith(".pdf")
        if is_pdf:
            return extract_pdf_text(raw)
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file type. Upload a PDF or a plain text file.",
            ) from exc
    if pasted_text is not None and pasted_text.strip():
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
