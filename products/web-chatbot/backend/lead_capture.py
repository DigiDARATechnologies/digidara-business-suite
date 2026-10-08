"""Whether, and how, an agent collects leads.

Lead capture is opt-in: it exists only if the owner saved at least one visible field in the
dashboard's Lead capture step. An agent with no saved fields just answers questions -- it creates no
leads, never asks for contact details, and the capture endpoint refuses.

On the website, any *required* field turns on the form shown before the chat opens; the server also
refuses chat messages until that form was filled in (see routers/chat.py).
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Agent, Conversation, Lead


def active_fields(agent: Agent) -> list[dict]:
    """The fields visitors are asked for (hidden ones are never asked)."""
    return [f for f in (agent.lead_capture_fields or []) if f.get("mode", "required") != "hidden"]


def capture_enabled(agent: Agent) -> bool:
    return bool(active_fields(agent))


def form_required(agent: Agent) -> bool:
    """True when the website must show the details form before the chat starts."""
    return agent.channel == "website" and any(f.get("mode", "required") == "required" for f in active_fields(agent))


def has_lead(db: Session, agent: Agent, visitor_id: str) -> bool:
    """Whether this visitor already submitted their details (their conversation has a lead)."""
    conversation_id = db.scalar(
        select(Conversation.id).where(
            Conversation.tenant_id == agent.tenant_id,
            Conversation.agent_id == agent.id,
            Conversation.visitor_id == visitor_id,
            Conversation.channel == agent.channel,
        )
    )
    if conversation_id is None:
        return False
    return db.scalar(select(Lead.id).where(Lead.conversation_id == conversation_id, Lead.tenant_id == agent.tenant_id)) is not None
