"""Ask for the owner's required lead details BEFORE the AI conversation starts (DM channels).

The website shows a details form before the chat opens. WhatsApp, Messenger and Instagram have no
form, so this module plays that role: while a required lead field is still missing, the bot itself
asks for it (one at a time), checks the answer with the same rules as the form, saves it on the lead,
and only then hands the chat to the AI. No AI call is made (and nothing is billed) while gating.

An agent with no required lead fields is untouched: the AI just converses (and may still ask for the
optional details itself, see prompt_builder.py).
"""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from lead_capture import active_fields
from lead_service import apply_lead_details
from lead_validation import DEFAULT_PHONE_REGION, phone_hint, validate_field_value
from models import Agent, Lead, Message, Tenant

GATED_CHANNELS = ("whatsapp", "messenger", "instagram")

RETRY_SUFFIX = "Please try again."
# After this many rejected answers inside the recent window, stop gating and let the AI take over
# (the visitor is clearly not answering; they must never be stuck).
MAX_REJECTED_ANSWERS = 2
_RECENT_AGENT_MESSAGES = 6

_PHONE_TOKEN_RE = re.compile(r"\+?\d[\d\s\-().]{5,}\d")


def _is_name_field(field: dict) -> bool:
    return field.get("key") == "name" or "name" in str(field.get("label", "")).lower()


def _known_value(lead: Lead, field: dict) -> str | None:
    ftype = field.get("type", "text")
    if ftype == "email":
        return lead.email
    if ftype == "phone":
        return lead.phone
    if _is_name_field(field):
        return lead.name or (lead.custom_fields or {}).get(field.get("key"))
    return (lead.custom_fields or {}).get(field.get("key"))


def missing_required(agent: Agent, lead: Lead) -> list[dict]:
    return [
        f for f in active_fields(agent)
        if f.get("mode", "required") == "required" and not _known_value(lead, f)
    ]


def _label(field: dict) -> str:
    return str(field.get("label") or field.get("key") or "details")


def _capitalize(name: str) -> str:
    return " ".join(word[:1].upper() + word[1:] for word in name.split())


def ask_text(agent: Agent, field: dict, lead: Lead) -> str:
    label = _label(field).lower()
    ftype = field.get("type", "text")
    greeting = f"Thanks {_capitalize(lead.name)}!" if lead.name else "Hi! Before we start,"
    ask = "could" if greeting.endswith(",") else "Could"
    if ftype == "phone":
        region = agent.phone_region or DEFAULT_PHONE_REGION
        return f"{greeting} {ask} you share your {label}? ({phone_hint(region)})"
    if ftype == "email":
        return f"{greeting} {ask} you share your {label}? (like name@example.com)"
    return f"{greeting} {ask} you share your {label}?"


def _candidates(field: dict, text: str) -> list[str]:
    """The visitor's reply as one answer, plus (for phones) any phone-looking part of it."""
    text = text.strip()
    found = [text]
    if field.get("type") == "phone":
        found.extend(m.group(0).strip() for m in _PHONE_TOKEN_RE.finditer(text))
    return found


def _recent_agent_texts(db: Session, conversation_id: str, limit: int) -> list[str]:
    return list(
        db.scalars(
            select(Message.text)
            .where(Message.conversation_id == conversation_id, Message.sender == "agent")
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
    )


def lead_gate_reply(
    db: Session, agent: Agent, tenant: Tenant, lead: Lead, channel: str, visitor_text: str, conversation_id: str
) -> str | None:
    """The bot's next question, or None when the AI should converse (nothing required is missing)."""
    if channel not in GATED_CHANNELS:
        return None
    missing = missing_required(agent, lead)
    if not missing:
        return None
    recent = _recent_agent_texts(db, conversation_id, _RECENT_AGENT_MESSAGES)
    if sum(1 for t in recent if t.endswith(RETRY_SUFFIX)) >= MAX_REJECTED_ANSWERS:
        return None

    field = missing[0]
    # Was our last message the question for this very field? Then this text is the answer to it.
    awaiting = bool(recent) and (recent[0] == ask_text(agent, field, lead) or recent[0].endswith(RETRY_SUFFIX))
    if not awaiting or not visitor_text.strip():
        return ask_text(agent, field, lead)

    region = agent.phone_region or DEFAULT_PHONE_REGION
    error = None
    for candidate in _candidates(field, visitor_text):
        clean, error = validate_field_value(field.get("type", "text"), candidate, _label(field), region)
        if clean is not None:
            apply_lead_details(db, tenant, lead, fields={_label(field): clean}, agent=agent)
            db.flush()
            remaining = missing_required(agent, lead)
            return ask_text(agent, remaining[0], lead) if remaining else None
    return f"{error} {RETRY_SUFFIX}"
