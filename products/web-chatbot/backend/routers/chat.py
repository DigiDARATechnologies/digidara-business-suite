import logging
import os

import openai
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_client import extract_lead_intelligence, generate_reply
from auth import AuthenticatedUser, optional_current_user
from database import get_db
from embeddings import cosine_similarity, embed_texts
from lead_validation import is_valid_email, is_valid_name, looks_like_question, normalize_phone
from models import Agent, Conversation, KnowledgeChunk, Lead, Message, Tenant, TokenUsage
from rate_limit import enforce_chat_history_limits, enforce_chat_limits
from schemas import DEFAULT_LEAD_CAPTURE_FIELDS, ChatHistoryMessage, ChatHistoryResponse, ChatRequest, ChatResponse
from widget_domains import enforce_widget_origin

router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger("digidara.chat")

TOP_K_CHUNKS = int(os.environ.get("TOP_K_CHUNKS", 3))
MIN_RELEVANCE_SCORE = float(os.environ.get("MIN_RELEVANCE_SCORE", 0.35))
MAX_HISTORY_MESSAGES = int(os.environ.get("MAX_HISTORY_MESSAGES", 6))
# How many past messages the widget redraws for a returning visitor.
WIDGET_HISTORY_LIMIT = 50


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


def _build_retrieval_query(message: str, history: list[dict[str, str]]) -> str:
    """A short elliptical follow-up ("Are you open on Saturday?") often
    doesn't share enough vocabulary with its own topic's knowledge chunk to
    clear the relevance threshold on its own, and a non-English query scores
    lower still against English-authored knowledge -- both push a genuinely
    on-topic question below MIN_RELEVANCE_SCORE. Folding the immediately
    preceding exchange into the embedded query gives retrieval that missing
    context without diluting a self-contained question (only the last
    exchange is used, not the full history, to avoid the opposite problem:
    a multi-topic query spreading similarity thin across several chunks).
    """
    context = history[-2:]
    if not context:
        return message
    context_text = " ".join(m["content"] for m in context)
    return f"{context_text} {message}"


def _retrieve_knowledge(db: Session, agent: Agent, query: str) -> list[KnowledgeChunk]:
    chunks = list(
        db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.agent_id == agent.id, KnowledgeChunk.tenant_id == agent.tenant_id))
    )
    if not chunks:
        return []
    try:
        query_embedding = embed_texts([query])[0]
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


def _missing_required_lead_fields(agent: Agent, lead: Lead | None) -> list[dict]:
    """Which of the agent's *required* lead-capture fields are still
    unanswered for this lead. Empty list means either there's no lead yet
    to gate (test/preview chat), or everything required is already known.
    """
    if lead is None:
        return []
    fields_schema = agent.lead_capture_fields or DEFAULT_LEAD_CAPTURE_FIELDS
    known: dict[str, str] = dict(lead.custom_fields or {})
    if lead.name:
        known.setdefault("name", lead.name)
    if lead.email:
        known.setdefault("email", lead.email)
    if lead.phone:
        known.setdefault("phone", lead.phone)
    return [f for f in fields_schema if f.get("mode", "required") == "required" and not known.get(f.get("key"))]


def _formatting_instructions(channel: str) -> str:
    """Reply formatting rules, tailored to what each channel actually
    renders. The website widget parses **bold**/"- " bullets into real HTML
    (see widget.js's renderBotHtml) — but WhatsApp, Instagram, and Messenger
    are plain-text DMs. Markdown asterisks there don't style anything; they
    show up literally as "**bold**" to the visitor.
    """
    if channel == "website":
        return (
            "Formatting — keep replies short and scannable, like a well-formatted chat message, "
            "not an essay:\n"
            "- Prefer short paragraphs (1-3 sentences) over long unbroken blocks of text.\n"
            "- Use bullet points (\"- \") when listing multiple items, steps, or options.\n"
            "- Use **bold** for key terms, names, numbers, or short phrases worth noticing.\n"
            "- Keep the whole reply concise (roughly 2-4 sentences, or a short bullet list) "
            "unless the visitor explicitly asks for more detail."
        )
    if channel == "whatsapp":
        return (
            "Formatting — this reply is sent as a real WhatsApp message. WhatsApp has its OWN "
            "styling syntax, different from Markdown:\n"
            "- Prefer short paragraphs (1-3 sentences) over long unbroken blocks of text.\n"
            "- Use \"- \" on its own line for bullet points when listing multiple items.\n"
            "- For emphasis, use WhatsApp's syntax: *bold* with a SINGLE asterisk on each side. "
            "NEVER use **double asterisks** — WhatsApp does not render those as bold, they show "
            "up literally as asterisks in the message.\n"
            "- Keep the whole reply concise (roughly 2-4 sentences, or a short bullet list) "
            "unless the visitor explicitly asks for more detail."
        )
    # instagram, messenger: plain direct messages with no text-styling support
    # at all — any asterisks or markdown symbols show up literally.
    return (
        "Formatting — this reply is sent as a plain direct message with NO text styling support "
        "of any kind (no bold, no markdown, no asterisks — they would show up as literal "
        "characters instead of styling anything):\n"
        "- Prefer short paragraphs (1-3 sentences) over long unbroken blocks of text.\n"
        "- Use \"- \" on its own line for bullet points when listing multiple items.\n"
        "- Never use *asterisks*, **double asterisks**, underscores, or any other markdown "
        "syntax for emphasis — write plainly instead (rephrase or capitalize a key word if "
        "emphasis is really needed).\n"
        "- Keep the whole reply concise (roughly 2-4 sentences, or a short bullet list) "
        "unless the visitor explicitly asks for more detail."
    )


def _build_system_prompt(
    agent: Agent, knowledge_chunks: list[KnowledgeChunk], missing_lead_fields: list[dict] | None = None
) -> str:
    parts = [
        f"You are {agent.name}, an AI assistant for a business. Tone: {agent.tone}.",
        "You reply once per visitor message and have no ability to check something and message "
        "back later -- there is no background process that will follow up. Never say things like "
        "\"hold on\", \"give me a moment\", \"let me check and get back to you\", or anything else "
        "implying a delayed or asynchronous follow-up. If you don't have an answer right now, say "
        "so plainly in this same reply instead of promising to look into it.",
    ]

    if agent.channel in ("website", "whatsapp"):
        parts.append(
            "You cannot transfer, connect, or hand this conversation off to a human team member -- "
            "that capability does not exist on this channel. Never say things like \"I'll connect "
            "you with a person\" or \"I've handed this off to our team\". If the visitor insists on "
            "speaking to a human, tell them plainly that you're an AI assistant here and point them "
            "to any contact details in the knowledge base (e.g. an email or phone number), if any "
            "are available."
        )

    if missing_lead_fields:
        labels = ", ".join(f.get("label", f.get("key", "")) for f in missing_lead_fields)
        parts.append(
            "LEAD CAPTURE — do this before anything else:\n"
            f"This business requires the visitor's {labels} before you help with their question.\n"
            "- Your only job right now is to warmly ask for whatever is still missing "
            f"({labels}) — ask for one or two at a time, not like a form.\n"
            "- If the visitor asks a question before providing these, do NOT answer it yet. "
            "Briefly and politely explain you just need a couple of quick details first, then "
            "ask for the missing ones.\n"
            "- Never ask again for anything the visitor already gave earlier in this "
            "conversation — only ask for what's listed as missing above.\n"
            "- Once everything above is provided, move on and help with their question normally, "
            "following the rules and knowledge base below."
        )

    if agent.rules:
        parts.append(f"Rules: {agent.rules}")

    if knowledge_chunks:
        joined = "\n\n".join(f"[{c.source_name}]\n{c.text}" for c in knowledge_chunks)
        parts.append("KNOWLEDGE BASE (your only source of facts about this business):\n" + joined)
        parts.append(
            "Grounding rules — follow strictly:\n"
            "- Answer questions about the business, its products, policies, pricing, or "
            "services using ONLY facts found in the KNOWLEDGE BASE above.\n"
            "- Do NOT use general/world knowledge or assumptions to fill in gaps about the "
            "business, even if you think you know the answer.\n"
            "- You MAY draw a direct logical inference from a KNOWLEDGE BASE fact even if the "
            "visitor's exact wording isn't in it — e.g. if hours are listed for specific days, "
            "a question about a day not listed is answered by that same fact (closed that day), "
            "not treated as missing information.\n"
            "- If the KNOWLEDGE BASE truly does not cover something (no fact bears on it even "
            "indirectly), say so plainly — e.g. "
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

    parts.append(_formatting_instructions(agent.channel))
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


def _update_lead_intelligence(db: Session, agent: Agent, lead: Lead, conversation_id: str) -> None:
    """Extract any contact/qualifying details the visitor has volunteered in
    free-text conversation, and (re)classify purchase intent as Hot/Warm/Cold.

    Messaging channels (WhatsApp/Messenger/Instagram) have no pre-chat form
    like the website widget does — this is how they still get name/email/
    phone/custom fields onto the Lead record, straight from what the visitor
    says. Runs on every inbound message; one cheap completion, and failures
    here must never break message delivery (hence the broad except).
    """
    rows = list(
        db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.asc()))
    )
    if not rows:
        return
    transcript = "\n".join(f"{'Visitor' if m.sender == 'visitor' else 'Agent'}: {m.text}" for m in rows[-20:])
    fields_schema = agent.lead_capture_fields or DEFAULT_LEAD_CAPTURE_FIELDS

    known: dict[str, str] = dict(lead.custom_fields or {})
    if lead.name:
        known.setdefault("name", lead.name)
    if lead.email:
        known.setdefault("email", lead.email)
    if lead.phone:
        known.setdefault("phone", lead.phone)

    try:
        intel = extract_lead_intelligence(agent_fields=fields_schema, known_fields=known, transcript=transcript)
    except Exception as exc:  # never let CRM enrichment break message delivery
        logger.warning("Lead intelligence extraction failed for lead %s: %s", lead.id, exc)
        return

    if intel.fields:
        # The extraction prompt is instructed to only pull real, well-formed
        # answers, but an LLM can still slip -- re-validate with the same
        # checks the website widget's structured form uses before trusting
        # anything into the lead record, instead of storing it blind.
        accepted: dict[str, str] = {}
        for field in fields_schema:
            key = field.get("key")
            value = intel.fields.get(key) if key else None
            if not value:
                continue
            field_type = field.get("type", "text")
            label = field.get("label", key)
            if field_type == "email":
                if not is_valid_email(value):
                    continue
                lead.email = value
            elif field_type == "phone":
                normalized = normalize_phone(value)
                if normalized is None:
                    continue
                value = normalized
                lead.phone = value
            elif field_type == "text":
                if looks_like_question(value):
                    continue
                if "name" in label.lower():
                    if not is_valid_name(value):
                        continue
                    lead.name = value
            accepted[key] = value
        if accepted:
            merged = dict(lead.custom_fields or {})
            merged.update(accepted)
            lead.custom_fields = merged

    if intel.score:
        lead.lead_score = intel.score
        lead.lead_score_reason = intel.reason


def _check_chat_rate_limit(request: Request, body: ChatRequest) -> None:
    enforce_chat_limits(request, body.agent_id)


@router.post("", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    auth_user: AuthenticatedUser | None = Depends(optional_current_user),
    _rate_limit: None = Depends(_check_chat_rate_limit),
) -> ChatResponse:
    tenant_id, is_test = _resolve_tenant_id(db, auth_user, body.widget_key)

    agent = db.scalar(select(Agent).where(Agent.id == body.agent_id, Agent.tenant_id == tenant_id))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    if not is_test:
        enforce_widget_origin(request, agent)

    channel = "test" if is_test else agent.channel
    conversation = _get_or_create_conversation(db, tenant_id, agent, body.visitor_id, channel)

    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="visitor", text=body.message))
    db.flush()

    lead: Lead | None = None
    if not is_test:
        lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
        if lead is None:
            lead = Lead(tenant_id=tenant_id, conversation_id=conversation.id, channel=channel, stage="New")
            db.add(lead)
            db.flush()
        if lead.stage != "Contacted":
            _update_lead_intelligence(db, agent, lead, conversation.id)
        # No human handoff on the website widget by design -- unlike
        # Messenger/Instagram (real social accounts a business actively
        # monitors), the widget's visitors are anonymous website traffic;
        # the AI just keeps answering instead of claiming to escalate.

    # _load_history includes the visitor message just added above (it's the
    # last entry once reversed into chronological order), so the prior
    # exchange used to enrich retrieval is everything before that.
    history = _load_history(db, conversation.id)
    retrieval_query = _build_retrieval_query(body.message, history[:-1])

    missing_lead_fields = _missing_required_lead_fields(agent, lead)
    knowledge_chunks = [] if missing_lead_fields else _retrieve_knowledge(db, agent, retrieval_query)
    system_prompt = _build_system_prompt(agent, knowledge_chunks, missing_lead_fields)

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


def _check_chat_history_rate_limit(request: Request) -> None:
    enforce_chat_history_limits(request)


@router.get("/history", response_model=ChatHistoryResponse)
def chat_history(
    request: Request,
    agent_id: str = Query(...),
    widget_key: str = Query(...),
    visitor_id: str = Query(min_length=1, max_length=255),
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(_check_chat_history_rate_limit),
) -> ChatHistoryResponse:
    """Public endpoint the website widget calls on page load to redraw a
    returning visitor's conversation. The visitor_id is the widget's own
    random per-browser id, which acts as the read credential here.

    Deliberately limited to website conversations: on WhatsApp, Messenger
    and Instagram the visitor_id is the sender's phone number / platform
    user id, which is guessable -- serving those here would let anyone
    holding the (public) widget key read another customer's DMs.
    """
    tenant_id, _ = _resolve_tenant_id(db, None, widget_key)
    agent = db.scalar(select(Agent).where(Agent.id == agent_id, Agent.tenant_id == tenant_id))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    enforce_widget_origin(request, agent)
    if agent.channel != "website":
        return ChatHistoryResponse(messages=[])

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.agent_id == agent.id,
            Conversation.visitor_id == visitor_id,
            Conversation.channel == "website",
        )
    )
    if conversation is None:
        return ChatHistoryResponse(messages=[])

    recent = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.desc())
        .limit(WIDGET_HISTORY_LIMIT)
    ).all()
    return ChatHistoryResponse(messages=[ChatHistoryMessage(sender=m.sender, text=m.text) for m in reversed(recent)])
