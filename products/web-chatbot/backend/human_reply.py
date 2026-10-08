"""The business owner replying to a customer from the dashboard.

Sending a reply puts the conversation into *human mode*: the AI stays quiet in that chat until the
owner clicks "Resume AI", so the customer never gets two answers. Human replies cost no AI tokens.

Delivery reuses each channel's own tested sender (the same one the AI replies go through):
* WhatsApp / Messenger / Instagram -- sent through the connected account. Meta only allows free-text
  replies within 24 hours of the customer's last message, so that window is checked first.
* Website -- nothing to send: the reply is stored and the widget picks it up (see /api/chat/poll).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import Conversation, InstagramConnection, Message, MessengerConnection, WhatsAppConnection

logger = logging.getLogger("digidara.human_reply")

REPLY_WINDOW = timedelta(hours=24)
# Each platform's own message length limit (website: our own).
MAX_CHARS = {"website": 2000, "whatsapp": 4096, "messenger": 2000, "instagram": 1000}
_CONNECTIONS = {"whatsapp": WhatsAppConnection, "messenger": MessengerConnection, "instagram": InstagramConnection}
_LABEL = {"website": "Website", "whatsapp": "WhatsApp", "messenger": "Messenger", "instagram": "Instagram"}


class ReplyError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def utcnow() -> datetime:
    """Naive UTC, like every Message.created_at."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def connection_id_for(db: Session, conversation: Conversation) -> str | None:
    model = _CONNECTIONS.get(conversation.channel)
    if model is None:
        return None
    return db.scalar(select(model.id).where(model.agent_id == conversation.agent_id, model.tenant_id == conversation.tenant_id))


def max_chars(channel: str) -> int:
    return MAX_CHARS.get(channel, 1000)


def reply_status(db: Session, conversation: Conversation) -> tuple[str | None, str | None]:
    """(None, None) when the owner can reply now, else (code, reason shown to the owner)."""
    channel = conversation.channel
    if channel == "website":
        return None, None
    label = _LABEL.get(channel, channel)
    if channel not in _CONNECTIONS:
        return "unsupported", "Replies are not available for this conversation."
    if connection_id_for(db, conversation) is None:
        return "not_connected", f"Your {label} account is no longer connected. Reconnect it to reply."
    if channel == "whatsapp":
        from routers.whatsapp import _is_opted_out  # WhatsApp policy: nothing at all to someone who opted out

        if _is_opted_out(db, conversation.tenant_id, conversation.visitor_id):
            return "opted_out", "This customer opted out of messages on WhatsApp, so you can't send them anything."
    last_visitor = db.scalar(
        select(func.max(Message.created_at)).where(Message.conversation_id == conversation.id, Message.sender == "visitor")
    )
    if last_visitor is None or utcnow() - last_visitor > REPLY_WINDOW:
        return "window_closed", (
            f"{label} only allows replies within 24 hours of the customer's last message. "
            "You can reply again as soon as they message you."
        )
    return None, None


def send_human_reply(db: Session, conversation: Conversation, user_id: str, text: str) -> Message:
    text = (text or "").strip()
    if not text:
        raise ReplyError(422, "empty", "Type a message first.")
    limit = max_chars(conversation.channel)
    if len(text) > limit:
        raise ReplyError(422, "too_long", f"{_LABEL.get(conversation.channel, 'This channel')} messages can be at most {limit} characters.")

    code, reason = reply_status(db, conversation)
    if code:
        raise ReplyError(409, code, reason or "You can't reply to this conversation right now.")

    if conversation.channel != "website":
        # Importing the routers registers each channel's sender (idempotent).
        import routers.instagram  # noqa: F401
        import routers.messenger  # noqa: F401
        import routers.whatsapp  # noqa: F401
        from channel_runtime import _SENDERS, ReplyJob

        job = ReplyJob(
            channel=conversation.channel,
            conversation_id=conversation.id,
            tenant_id=conversation.tenant_id,
            agent_id=conversation.agent_id,
            visitor_id=conversation.visitor_id,
            connection_id=connection_id_for(db, conversation) or "",
        )
        try:
            _SENDERS[conversation.channel](db, job, text)
        except Exception as exc:  # noqa: BLE001 -- provider/network errors: report, don't crash
            logger.exception("Human reply failed channel=%s conversation=%s", conversation.channel, conversation.id)
            detail = str(exc).strip().splitlines()[0][:160] if str(exc).strip() else "unknown error"
            raise ReplyError(
                502, "send_failed",
                f"{_LABEL.get(conversation.channel, 'The channel')} did not accept the message ({detail}). Nothing was sent.",
            ) from exc

    message = Message(conversation_id=conversation.id, tenant_id=conversation.tenant_id, sender="agent", text=text, sent_by_user_id=user_id)
    db.add(message)
    set_human_mode(conversation, True)
    db.commit()
    db.refresh(message)
    return message


def set_human_mode(conversation: Conversation, enabled: bool) -> None:
    conversation.human_mode = enabled
    conversation.human_mode_at = utcnow() if enabled else None
