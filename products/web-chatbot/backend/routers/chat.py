"""Website widget + dashboard "Test chat" HTTP endpoints.

This module only handles HTTP concerns (rate limiting, tenant/agent lookup,
allowed-origin check, error mapping, SSE framing). The reply itself comes from
ai_engine.generate_agent_reply / stream_agent_reply -- the same engine every
other channel uses.
"""
import json
import logging
from datetime import datetime

import openai
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_engine import SKIP_NO_CREDIT, AgentReply, generate_agent_reply, get_or_create_conversation, stream_agent_reply
from auth import AuthenticatedUser, optional_current_user
from billing_service import OUT_OF_CREDIT_OWNER_DETAIL, OUT_OF_CREDIT_VISITOR_REPLY
from lead_capture import form_required, has_lead
from database import SessionLocal, get_db
from models import Agent, Conversation, Message, Tenant
from rate_limit import enforce_chat_history_limits, enforce_chat_limits, enforce_poll_limits
from schemas import ChatHistoryMessage, ChatHistoryResponse, ChatPollMessage, ChatPollResponse, ChatRequest, ChatResponse, ToolCallOut
from widget_domains import enforce_widget_origin

router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger("digidara.chat")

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


def _check_chat_rate_limit(request: Request, body: ChatRequest) -> None:
    enforce_chat_limits(request, body.agent_id)


def _map_provider_error(exc: Exception) -> HTTPException:
    if isinstance(exc, openai.RateLimitError):
        logger.warning("AI provider rate limited: %s", exc)
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="The assistant is busy, please try again shortly.")
    if isinstance(exc, (openai.AuthenticationError, openai.NotFoundError, RuntimeError)):
        logger.error("AI provider configuration error: %s", exc)
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="The assistant is misconfigured.")
    if isinstance(exc, openai.APIConnectionError):
        logger.error("AI provider connection error: %s", exc)
        return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not reach the assistant. Try again shortly.")
    logger.error("AI provider API error: %s", exc)
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="The assistant had a problem replying. Try again shortly.")


_PROVIDER_ERRORS = (openai.OpenAIError, RuntimeError)


def _resolve_request(
    db: Session, body: ChatRequest, request: Request, auth_user: AuthenticatedUser | None
) -> tuple[str, bool, Agent, str, str]:
    """Shared by the normal and streaming endpoints:
    (tenant_id, is_test, agent, conversation_channel, prompt_channel)."""
    tenant_id, is_test = _resolve_tenant_id(db, auth_user, body.widget_key)
    agent = db.scalar(select(Agent).where(Agent.id == body.agent_id, Agent.tenant_id == tenant_id))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    if not is_test:
        enforce_widget_origin(request, agent)
        # The owner asked for details before chatting: nobody skips the form by calling the API directly.
        if form_required(agent) and not has_lead(db, agent, body.visitor_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="lead_required")
    conversation_channel = "test" if is_test else agent.channel
    # The owner's Test chat may simulate any channel; real visitors always get the agent's own.
    prompt_channel = (body.simulate_channel or agent.channel) if is_test else agent.channel
    return tenant_id, is_test, agent, conversation_channel, prompt_channel


def _to_response(reply: AgentReply, is_test: bool) -> ChatResponse:
    if reply.text is None:
        if reply.skipped_reason == SKIP_NO_CREDIT:
            if is_test:
                raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=OUT_OF_CREDIT_OWNER_DETAIL)
            return ChatResponse(conversation_id=reply.conversation_id, reply=OUT_OF_CREDIT_VISITOR_REPLY)
        return ChatResponse(conversation_id=reply.conversation_id, reply="")
    return ChatResponse(
        conversation_id=reply.conversation_id,
        reply=reply.text,
        tool_calls=[ToolCallOut(**t) for t in reply.tool_calls] if is_test else None,
        knowledge_mode=reply.mode if is_test else None,
    )


@router.post("", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    auth_user: AuthenticatedUser | None = Depends(optional_current_user),
    _rate_limit: None = Depends(_check_chat_rate_limit),
) -> ChatResponse:
    tenant_id, is_test, agent, conversation_channel, prompt_channel = _resolve_request(db, body, request, auth_user)
    conversation = get_or_create_conversation(db, tenant_id, agent, body.visitor_id, conversation_channel)
    try:
        reply = generate_agent_reply(db, agent, conversation, body.message, prompt_channel, dry_run=is_test)
    except _PROVIDER_ERRORS as exc:
        raise _map_provider_error(exc) from exc
    return _to_response(reply, is_test)


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post("/stream")
def chat_stream(
    body: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    auth_user: AuthenticatedUser | None = Depends(optional_current_user),
    _rate_limit: None = Depends(_check_chat_rate_limit),
) -> StreamingResponse:
    """Server-Sent Events version of POST /api/chat for the website widget.

    Events: {"type":"delta","text"} while the reply is generated, {"type":"reset"}
    if text shown so far must be discarded (the model went on to call a tool),
    then one {"type":"done","reply","conversation_id"} (billing already recorded)
    or {"type":"error","detail"}.
    """
    tenant_id, is_test, agent, conversation_channel, prompt_channel = _resolve_request(db, body, request, auth_user)
    agent_id, message, visitor_id = agent.id, body.message, body.visitor_id

    def events():
        # The streaming body outlives the request-scoped dependency session,
        # so the generator owns its own session.
        with SessionLocal() as session:
            live_agent = session.get(Agent, agent_id)
            conversation = get_or_create_conversation(session, tenant_id, live_agent, visitor_id, conversation_channel)
            try:
                for event in stream_agent_reply(session, live_agent, conversation, message, prompt_channel, dry_run=is_test):
                    if event["type"] != "done":
                        yield _sse(event)
                        continue
                    try:
                        response = _to_response(event["reply"], is_test)
                    except HTTPException as exc:
                        yield _sse({"type": "error", "detail": exc.detail})
                        return
                    yield _sse(
                        {
                            "type": "done",
                            "reply": response.reply,
                            "conversation_id": response.conversation_id,
                            "tool_calls": [t.model_dump() for t in response.tool_calls] if response.tool_calls else None,
                            "knowledge_mode": response.knowledge_mode,
                        }
                    )
            except _PROVIDER_ERRORS as exc:
                yield _sse({"type": "error", "detail": _map_provider_error(exc).detail})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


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
    return ChatHistoryResponse(
        messages=[
            ChatHistoryMessage(
                sender=m.sender, text=m.text, id=m.id, human=m.sent_by_user_id is not None, created_at=m.created_at
            )
            for m in reversed(recent)
        ]
    )


@router.get("/poll", response_model=ChatPollResponse)
def chat_poll(
    request: Request,
    agent_id: str = Query(...),
    widget_key: str = Query(...),
    visitor_id: str = Query(min_length=1, max_length=255),
    since: str | None = Query(default=None, max_length=40),
    db: Session = Depends(get_db),
) -> ChatPollResponse:
    """Public endpoint the website widget calls every few seconds while it is open, so a reply the business
    typed in the dashboard reaches the visitor. Only human replies are returned (the AI's own answers already
    arrive in the response to the visitor's message). The visitor_id is the read credential, as for /history."""
    enforce_poll_limits(request, visitor_id)
    tenant_id, _ = _resolve_tenant_id(db, None, widget_key)
    agent = db.scalar(select(Agent).where(Agent.id == agent_id, Agent.tenant_id == tenant_id))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    enforce_widget_origin(request, agent)
    if agent.channel != "website":
        return ChatPollResponse(messages=[])

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.agent_id == agent.id,
            Conversation.visitor_id == visitor_id,
            Conversation.channel == "website",
        )
    )
    if conversation is None:
        return ChatPollResponse(messages=[])

    after = None
    if since:
        try:
            after = datetime.fromisoformat(since.replace("Z", ""))
        except ValueError:
            after = None
    query = select(Message).where(Message.conversation_id == conversation.id, Message.sent_by_user_id.is_not(None))
    if after is not None:
        query = query.where(Message.created_at > after)
    rows = db.scalars(query.order_by(Message.created_at.asc()).limit(50)).all()
    return ChatPollResponse(
        messages=[ChatPollMessage(id=m.id, text=m.text, created_at=m.created_at) for m in rows],
        human_mode=conversation.human_mode,
    )
