"""The business owner's conversation inbox: read every chat, reply to customers yourself, hand a chat back to the AI.

Everything is scoped to the signed-in user's tenant. Dashboard "test chat" conversations are left out.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from database import get_db
from human_reply import ReplyError, max_chars, reply_status, send_human_reply, set_human_mode
from media_store import MessageMedia
from models import Agent, Conversation, Lead, Message
from rate_limit import enforce_reply_limits

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

CHANNELS = {"website", "whatsapp", "messenger", "instagram"}
PREVIEW_CHARS = 140
MAX_TRANSCRIPT_MESSAGES = 500


class LeadBrief(BaseModel):
    id: str
    name: str | None
    email: str | None
    phone: str | None
    lead_score: str | None
    stage: str


class LastMessage(BaseModel):
    sender: str
    text: str
    human: bool = False


class ConversationItem(BaseModel):
    id: str
    channel: str
    agent_id: str
    agent_name: str
    visitor_label: str
    lead: LeadBrief | None
    last_message: LastMessage | None
    last_message_at: datetime | None
    started_at: datetime
    message_count: int
    needs_human: bool
    human_mode: bool


class ConversationList(BaseModel):
    items: list[ConversationItem]
    total: int


class MediaOut(BaseModel):
    id: str
    kind: str  # image | sticker
    mime: str


class TranscriptMessage(BaseModel):
    id: str
    sender: str
    text: str
    created_at: datetime
    human: bool = False  # typed by a person at the business, not the AI
    media: list[MediaOut] = []  # pictures the customer sent with this message


class LeadDetail(LeadBrief):
    lead_score_reason: str | None
    conversation_summary: str | None


class ConversationDetail(BaseModel):
    id: str
    channel: str
    agent_id: str
    agent_name: str
    visitor_label: str
    started_at: datetime
    needs_human: bool
    handoff_requested_at: datetime | None
    handoff_reason: str | None
    human_mode: bool
    reply_allowed: bool
    reply_blocked_reason: str | None
    max_reply_chars: int
    lead: LeadDetail | None
    messages: list[TranscriptMessage]
    messages_truncated: bool


class ReplyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4096)


class ReplyResult(BaseModel):
    message: TranscriptMessage
    human_mode: bool


class HumanModeRequest(BaseModel):
    enabled: bool


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def visitor_label(channel: str, visitor_id: str, lead_name: str | None) -> str:
    """A readable name for the other side: the lead's name, else something derived from the channel id."""
    if lead_name:
        return lead_name
    tail = visitor_id[-4:] if visitor_id else ""
    if channel == "whatsapp":
        return f"+{visitor_id}" if visitor_id.isdigit() else f"WhatsApp user {tail}"
    if channel == "website":
        return f"Website visitor ·{tail}" if tail else "Website visitor"
    return f"{channel.capitalize()} user ·{tail}" if tail else f"{channel.capitalize()} user"


def _owned(db: Session, user: AuthenticatedUser, conversation_id: str) -> Conversation:
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.tenant_id == user.tenant_id, Conversation.channel != "test"
        )
    )
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conversation


@router.get("", response_model=ConversationList)
def list_conversations(
    channel: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    needs_human: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> ConversationList:
    tenant_id = user.tenant_id
    stats = (
        select(
            Message.conversation_id.label("cid"),
            func.max(Message.created_at).label("last_at"),
            func.min(Message.created_at).label("first_at"),
            func.count().label("n"),
        )
        .where(Message.tenant_id == tenant_id)
        .group_by(Message.conversation_id)
        .subquery()
    )

    conditions = [Conversation.tenant_id == tenant_id, Conversation.channel != "test"]
    if channel:
        if channel not in CHANNELS:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unknown channel")
        conditions.append(Conversation.channel == channel)
    if needs_human:
        conditions.append(Conversation.handoff_requested_at.is_not(None))
    term = (q or "").strip()
    if term:
        pattern = f"%{_escape_like(term)}%"
        conditions.append(
            or_(
                exists().where(Message.conversation_id == Conversation.id, Message.text.ilike(pattern, escape="\\")),
                exists().where(
                    Lead.conversation_id == Conversation.id,
                    Lead.tenant_id == tenant_id,
                    or_(
                        Lead.name.ilike(pattern, escape="\\"),
                        Lead.email.ilike(pattern, escape="\\"),
                        Lead.phone.ilike(pattern, escape="\\"),
                    ),
                ),
                Conversation.visitor_id.ilike(pattern, escape="\\"),
            )
        )

    base = select(Conversation, stats.c.last_at, stats.c.n, stats.c.first_at).join(stats, stats.c.cid == Conversation.id).where(*conditions)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(base.order_by(stats.c.last_at.desc(), Conversation.id).limit(limit).offset(offset)).all()
    ids = [c.id for c, _, _, _ in rows]
    if not ids:
        return ConversationList(items=[], total=total)

    # The newest message of each conversation on this page, for the preview line. Joins on the
    # (conversation, latest timestamp) pair already computed above -- no window functions, so it also
    # runs on MySQL 5.7.
    last: dict[str, LastMessage] = {}
    newest = db.execute(
        select(Message.conversation_id, Message.sender, Message.text, Message.sent_by_user_id)
        .join(stats, (stats.c.cid == Message.conversation_id) & (stats.c.last_at == Message.created_at))
        .where(Message.conversation_id.in_(ids))
    )
    for cid, sender, text, sent_by in newest:
        last.setdefault(cid, LastMessage(sender=sender, text=text[:PREVIEW_CHARS], human=sent_by is not None))
    leads = {l.conversation_id: l for l in db.scalars(select(Lead).where(Lead.conversation_id.in_(ids), Lead.tenant_id == tenant_id))}
    agents = dict(db.execute(select(Agent.id, Agent.name).where(Agent.tenant_id == tenant_id)).all())

    items = []
    for conversation, last_at, count, first_at in rows:
        lead = leads.get(conversation.id)
        items.append(
            ConversationItem(
                id=conversation.id,
                channel=conversation.channel,
                agent_id=conversation.agent_id,
                agent_name=(agents.get(conversation.agent_id) or "").strip(),
                visitor_label=visitor_label(conversation.channel, conversation.visitor_id, lead.name if lead else None),
                lead=LeadBrief(id=lead.id, name=lead.name, email=lead.email, phone=lead.phone, lead_score=lead.lead_score, stage=lead.stage) if lead else None,
                last_message=last.get(conversation.id),
                last_message_at=last_at,
                # Message times are UTC; the conversation's own created_at follows the database server's timezone.
                started_at=first_at or conversation.created_at,
                message_count=int(count),
                needs_human=conversation.handoff_requested_at is not None,
                human_mode=conversation.human_mode,
            )
        )
    return ConversationList(items=items, total=total)


@router.get("/media/{media_id}")
def get_media(
    media_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Response:
    """A picture a customer sent. Only the tenant that owns the conversation can fetch it."""
    row = db.scalar(select(MessageMedia).where(MessageMedia.id == media_id, MessageMedia.tenant_id == user.tenant_id))
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return Response(
        content=row.data,
        media_type=row.mime,
        headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff", "Content-Disposition": "inline"},
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> ConversationDetail:
    conversation = _owned(db, user, conversation_id)

    newest_first = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation.id, Message.tenant_id == user.tenant_id)
            .order_by(Message.created_at.desc())
            .limit(MAX_TRANSCRIPT_MESSAGES + 1)
        )
    )
    truncated = len(newest_first) > MAX_TRANSCRIPT_MESSAGES
    messages = list(reversed(newest_first[:MAX_TRANSCRIPT_MESSAGES]))

    media_by_message: dict[str, list[MediaOut]] = {}
    if messages:
        # ids only: the pictures themselves are fetched one by one, never loaded here
        for media_id, message_id, kind, mime in db.execute(
            select(MessageMedia.id, MessageMedia.message_id, MessageMedia.kind, MessageMedia.mime).where(
                MessageMedia.message_id.in_([m.id for m in messages]), MessageMedia.tenant_id == user.tenant_id
            )
        ):
            media_by_message.setdefault(message_id, []).append(MediaOut(id=media_id, kind=kind, mime=mime))

    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id, Lead.tenant_id == user.tenant_id))
    agent = db.get(Agent, conversation.agent_id)
    first_at = db.scalar(select(func.min(Message.created_at)).where(Message.conversation_id == conversation.id, Message.tenant_id == user.tenant_id))
    blocked_code, blocked_reason = reply_status(db, conversation)
    return ConversationDetail(
        id=conversation.id,
        channel=conversation.channel,
        agent_id=conversation.agent_id,
        agent_name=(agent.name if agent else "").strip(),
        visitor_label=visitor_label(conversation.channel, conversation.visitor_id, lead.name if lead else None),
        started_at=first_at or conversation.created_at,
        needs_human=conversation.handoff_requested_at is not None,
        handoff_requested_at=conversation.handoff_requested_at,
        handoff_reason=conversation.handoff_reason,
        human_mode=conversation.human_mode,
        reply_allowed=blocked_code is None,
        reply_blocked_reason=blocked_reason,
        max_reply_chars=max_chars(conversation.channel),
        lead=LeadDetail(
            id=lead.id, name=lead.name, email=lead.email, phone=lead.phone, lead_score=lead.lead_score, stage=lead.stage,
            lead_score_reason=lead.lead_score_reason, conversation_summary=lead.conversation_summary,
        ) if lead else None,
        messages=[
            TranscriptMessage(id=m.id, sender=m.sender, text=m.text, created_at=m.created_at, human=m.sent_by_user_id is not None, media=media_by_message.get(m.id, []))
            for m in messages
        ],
        messages_truncated=truncated,
    )


@router.post("/{conversation_id}/reply", response_model=ReplyResult, status_code=status.HTTP_201_CREATED)
def reply_to_conversation(
    conversation_id: str,
    body: ReplyRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> ReplyResult:
    """Send a message to the customer as the business. Switches the chat to human mode so the AI stays quiet."""
    enforce_reply_limits(user.tenant_id)
    conversation = _owned(db, user, conversation_id)
    try:
        message = send_human_reply(db, conversation, user.user_id, body.text)
    except ReplyError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return ReplyResult(
        message=TranscriptMessage(id=message.id, sender=message.sender, text=message.text, created_at=message.created_at, human=True),
        human_mode=True,
    )


@router.post("/{conversation_id}/human-mode")
def set_conversation_human_mode(
    conversation_id: str,
    body: HumanModeRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> dict:
    """Take over a chat (the AI goes quiet) or hand it back ("Resume AI")."""
    conversation = _owned(db, user, conversation_id)
    set_human_mode(conversation, body.enabled)
    db.commit()
    return {"human_mode": conversation.human_mode}
