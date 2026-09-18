import logging
import os
import re

import openai
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_client import generate_reply
from auth import AuthenticatedUser, optional_current_user
from database import get_db
from embeddings import cosine_similarity, embed_texts
from models import Agent, Conversation, KnowledgeChunk, Lead, Message, Tenant, TokenUsage
from schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger("digidara.chat")

TOP_K_CHUNKS = int(os.environ.get("TOP_K_CHUNKS", 3))
MIN_RELEVANCE_SCORE = float(os.environ.get("MIN_RELEVANCE_SCORE", 0.35))
MAX_HISTORY_MESSAGES = int(os.environ.get("MAX_HISTORY_MESSAGES", 6))


def _resolve_tenant_id(db: Session, auth_user: AuthenticatedUser | None, widget_key: str | None) -> tuple[str, bool]:
    if auth_user is not None:
        return auth_user.tenant_id, True

    if not widget_key:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="widget_key is required")
    tenant = db.scalar(select(Tenant).where(Tenant.widget_key == widget_key))
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid widget key")
    return tenant.id, False


def _get_or_create_conversation(db: Session, tenant_id: str, agent: Agent, visitor_id: str, channel: str) -> Conversation:
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.agent_id == agent.id,
            Conversation.visitor_id == visitor_id,
            Conversation.channel == channel,
        )
    )
    if conversation is None:
        conversation = Conversation(tenant_id=tenant_id, agent_id=agent.id, channel=channel, visitor_id=visitor_id)
        db.add(conversation)
        db.flush()
    return conversation


def _retrieve_knowledge(db: Session, agent: Agent, message: str) -> list[KnowledgeChunk]:
    chunks = list(
        db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.agent_id == agent.id, KnowledgeChunk.tenant_id == agent.tenant_id))
    )
    if not chunks:
        return []
    try:
        query_embedding = embed_texts([message])[0]
    except Exception as exc:  # openai SDK errors
        logger.error("Embedding request failed during retrieval: %s", exc)
        return []

    # A chunk embedded under a different model (e.g. before EMBEDDING_MODEL was
    # changed, or before embedding_model was tracked at all) has a different
    # vector dimension than the current query embedding. Comparing those is
    # meaningless — and would previously crash cosine_similarity's np.dot —
    # so skip them instead of letting stale vectors corrupt retrieval.
    query_dim = len(query_embedding)
    scored: list[tuple[KnowledgeChunk, float]] = []
    stale = 0
    for c in chunks:
        if len(c.embedding) != query_dim:
            stale += 1
            continue
        scored.append((c, cosine_similarity(query_embedding, c.embedding)))
    if stale:
        logger.warning(
            "Skipped %d stale-embedding knowledge chunk(s) for agent %s (dimension mismatch "
            "with current embedding model). Run scripts/reembed_knowledge.py to fix.",
            stale,
            agent.id,
        )

    scored.sort(key=lambda item: item[1], reverse=True)
    # Only keep chunks above the relevance threshold, up to TOP_K_CHUNKS
    return [c for c, score in scored[:TOP_K_CHUNKS] if score >= MIN_RELEVANCE_SCORE]


_PHONE_PATTERN = re.compile(r"(\+?\d[\d\-.\s()]{6,17}\d)")


def _extract_phone(text: str) -> str | None:
    """Pull a plausible phone number out of a free-text chat message.

    Used on channels (Instagram, Messenger) that don't expose the visitor's
    phone number through the platform itself, so the only way to get one is
    if the visitor types it in the conversation.
    """
    match = _PHONE_PATTERN.search(text)
    if not match:
        return None
    candidate = re.sub(r"[^\d+]", "", match.group(1))
    digit_count = len(re.sub(r"\D", "", candidate))
    if not (8 <= digit_count <= 15):
        return None
    return candidate


def _build_system_prompt(agent: Agent, knowledge_chunks: list[KnowledgeChunk], request_phone: bool = False) -> str:
    parts = [
        f"You are {agent.name}, an AI assistant for a business. Tone: {agent.tone}."
    ]
    if agent.rules:
        parts.append(f"Rules: {agent.rules}")

    if request_phone:
        parts.append(
            "Lead capture — this channel does not give us the visitor's phone number "
            "automatically. Once the conversation shows genuine interest (not on the very "
            "first message), naturally ask for a phone number so the team can follow up "
            "-- e.g. \"Could you share a phone number so our team can reach you?\" Ask at "
            "most once every few messages, and don't be pushy if the visitor doesn't answer "
            "or declines."
        )

    if knowledge_chunks:
        joined = "\n\n".join(f"[{c.source_name}]\n{c.text}" for c in knowledge_chunks)
        parts.append("KNOWLEDGE BASE (your only source of facts about this business):\n" + joined)
        parts.append(
            "Grounding rules — follow strictly:\n"
            "- Answer questions about the business, its products, policies, pricing, or "
            "services using ONLY facts found in the KNOWLEDGE BASE above.\n"
            "- Do NOT use general/world knowledge or assumptions to fill in gaps about the "
            "business, even if you think you know the answer.\n"
            "- If the KNOWLEDGE BASE does not cover something, say so plainly — e.g. "
            "\"I don't have that information yet, but I can pass your question along to the "
            "team.\" Never guess or make something up.\n"
            "- Ordinary conversation (greetings, small talk, clarifying questions) is fine "
            "without knowledge-base support — the restriction above is only for business facts."
        )
    else:
        parts.append(
            "No knowledge base content was retrieved for this message. Do not answer "
            "questions about the business, its products, policies, pricing, or services from "
            "general knowledge or assumptions — say you don't have that information yet and "
            "offer to pass the question along to the team. You may still greet the visitor "
            "and make normal conversation."
        )

    parts.append(
        "Formatting — keep replies short and scannable, like a well-formatted chat message, "
        "not an essay:\n"
        "- Prefer short paragraphs (1-3 sentences) over long unbroken blocks of text.\n"
        "- Use bullet points (\"- \") when listing multiple items, steps, or options.\n"
        "- Use **bold** for key terms, names, numbers, or short phrases worth noticing.\n"
        "- Keep the whole reply concise (roughly 2-4 sentences, or a short bullet list) "
        "unless the visitor explicitly asks for more detail."
    )
    return "\n\n".join(parts)


def _load_history(db: Session, conversation_id: str) -> list[dict[str, str]]:
    rows = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(MAX_HISTORY_MESSAGES)
        )
    )
    rows.reverse()
    history = [{"role": "user" if m.sender == "visitor" else "assistant", "content": m.text} for m in rows]
    # The Messages API requires the first message to have role "user"; trim
    # any leading assistant turns left over from a truncated window.
    while history and history[0]["role"] != "user":
        history.pop(0)
    return history


@router.post("", response_model=ChatResponse)
def chat(body: ChatRequest, db: Session = Depends(get_db), auth_user: AuthenticatedUser | None = Depends(optional_current_user)) -> ChatResponse:
    tenant_id, is_test = _resolve_tenant_id(db, auth_user, body.widget_key)

    agent = db.scalar(select(Agent).where(Agent.id == body.agent_id, Agent.tenant_id == tenant_id))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    channel = "test" if is_test else agent.channel
    conversation = _get_or_create_conversation(db, tenant_id, agent, body.visitor_id, channel)

    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="visitor", text=body.message))
    db.flush()

    if not is_test:
        existing_lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
        if existing_lead is None:
            db.add(Lead(tenant_id=tenant_id, conversation_id=conversation.id, channel=channel, stage="New"))

    knowledge_chunks = _retrieve_knowledge(db, agent, body.message)
    system_prompt = _build_system_prompt(agent, knowledge_chunks)
    history = _load_history(db, conversation.id)

    try:
        reply = generate_reply(system_prompt=system_prompt, history=history)
    except openai.RateLimitError as exc:
        logger.warning("AI provider rate limited: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="The assistant is busy, please try again shortly.") from exc
    except (openai.AuthenticationError, openai.NotFoundError, RuntimeError) as exc:
        logger.error("AI provider configuration error: %s", exc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="The assistant is misconfigured.") from exc
    except openai.APIConnectionError as exc:
        logger.error("AI provider connection error: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not reach the assistant. Try again shortly.") from exc
    except openai.APIStatusError as exc:
        logger.error("AI provider API error: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="The assistant had a problem replying. Try again shortly.") from exc

    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="agent", text=reply.text))
    db.add(
        TokenUsage(
            tenant_id=tenant_id,
            agent_id=agent.id,
            conversation_id=conversation.id,
            provider="openai",
            input_tokens=reply.usage.input_tokens,
            output_tokens=reply.usage.output_tokens,
        )
    )
    db.commit()

    return ChatResponse(conversation_id=conversation.id, reply=reply.text)
