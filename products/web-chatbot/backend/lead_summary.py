"""AI summary of a lead's conversation, for the business owner.

Written once contact details have been captured (or the AI scored the lead) and
refreshed as the chat grows, so the owner sees "what this person wants" without
reading the whole transcript. The summary call is billed like any other AI call.
"""
from __future__ import annotations

import logging
from typing import Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_client import ChatUsage
from billing_service import has_credit, record_usage
from models import Agent, Conversation, Lead, Message

logger = logging.getLogger("digidara.summary")

# Refresh the summary after this many new messages (visitor + agent combined).
REFRESH_EVERY_MESSAGES = 6
# Only the most recent messages are sent; each is clipped, so the call stays cheap.
MAX_TRANSCRIPT_MESSAGES = 40
MAX_MESSAGE_CHARS = 500

Summarizer = Callable[[str, "str | None"], "tuple[str, ChatUsage]"]


def has_contact_or_score(lead: Lead) -> bool:
    return bool(lead.name or lead.email or lead.phone or lead.lead_score)


def _transcript(db: Session, conversation_id: str) -> tuple[str, int]:
    total = db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == conversation_id)) or 0
    rows = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(MAX_TRANSCRIPT_MESSAGES)
        )
    )
    rows.reverse()
    lines = [f"{'Visitor' if m.sender == 'visitor' else 'Assistant'}: {m.text[:MAX_MESSAGE_CHARS]}" for m in rows]
    return "\n".join(lines), total


def refresh_lead_summary(
    db: Session,
    agent: Agent,
    conversation: Conversation,
    lead: Lead | None,
    summarize: Summarizer,
    *,
    force: bool = False,
) -> bool:
    """Create or refresh `lead.conversation_summary`. Returns True if it changed.

    Never raises for provider trouble when called from the chat flow: callers
    wrap it, because a failed summary must not break (or un-send) a reply.
    """
    if lead is None or (not force and not has_contact_or_score(lead)):
        return False
    transcript, total = _transcript(db, conversation.id)
    if not transcript:
        return False
    if not force and lead.conversation_summary and total - (lead.summary_message_count or 0) < REFRESH_EVERY_MESSAGES:
        return False
    if not has_credit(db, lead.tenant_id):
        return False

    text, usage = summarize(transcript, lead.conversation_summary)
    text = text.strip()
    if not text:
        return False
    lead.conversation_summary = text[:2000]
    lead.summary_message_count = total
    record_usage(db, tenant_id=lead.tenant_id, agent_id=agent.id, conversation_id=conversation.id, usage=usage, reply=False)
    db.commit()
    return True
