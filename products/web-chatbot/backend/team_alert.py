"""WhatsApp alert to the company's own team when a lead comes in on any channel.

Off unless TEAM_ALERT_TENANT_EMAIL and TEAM_ALERT_NUMBERS are both set, and it only ever fires for the
tenant that owns that login email -- other customers' leads are never forwarded. The alert is an approved
WhatsApp message template (TEAM_ALERT_TEMPLATE, six body variables: channel, name, phone, email, score,
details+summary) because WhatsApp only allows free text to someone who messaged the number in the last
24 hours. The full transcript follows as a plain text message, which WhatsApp delivers only inside that window.

Each lead alerts once (leads.team_alert_sent_at, claimed atomically). Best effort: a failure here is logged
and never breaks the chat.
"""
from __future__ import annotations

import logging
import os
import re
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from crypto_utils import decrypt_token
from lead_capture import active_fields
from models import Agent, Conversation, Lead, Message, User, WhatsAppConnection
from whatsapp_client import send_whatsapp_template, send_whatsapp_text

logger = logging.getLogger("digidara.team_alert")

CHANNEL_LABELS = {"widget": "Website chatbot", "whatsapp": "WhatsApp", "instagram": "Instagram", "messenger": "Messenger"}
MAX_PARAM_CHARS = 900
MAX_TRANSCRIPT_MESSAGES = 40
MAX_MESSAGE_CHARS = 500


def _settings() -> tuple[str, list[str], str, str] | None:
    email = os.environ.get("TEAM_ALERT_TENANT_EMAIL", "").strip().lower()
    numbers = [re.sub(r"\D", "", n) for n in os.environ.get("TEAM_ALERT_NUMBERS", "").split(",")]
    numbers = [n for n in numbers if n]
    if not email or not numbers:
        return None
    template = os.environ.get("TEAM_ALERT_TEMPLATE", "new_lead_alert").strip()
    language = os.environ.get("TEAM_ALERT_TEMPLATE_LANG", "en").strip()
    return email, numbers, template, language


def _param(value: object, limit: int = MAX_PARAM_CHARS) -> str:
    """Template variables may not be empty or contain newlines, tabs or 4+ spaces."""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit] or "Not provided"


def _has_details(lead: Lead) -> bool:
    return bool(lead.name or lead.email or lead.lead_score or lead.custom_fields)


def _details_and_summary(lead: Lead, agent: Agent | None) -> str:
    labels = {str(f.get("key")): f.get("label") or f.get("key") for f in active_fields(agent)} if agent else {}
    parts = []
    for key, value in (lead.custom_fields or {}).items():
        if value:
            parts.append(f"{labels.get(key, key)}: {value}")
    if lead.conversation_summary:
        parts.append(f"Summary: {lead.conversation_summary}")
    elif lead.lead_score_reason:
        parts.append(f"Notes: {lead.lead_score_reason}")
    return " | ".join(parts)


def _transcript(db: Session, conversation_id: str) -> str:
    rows = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(MAX_TRANSCRIPT_MESSAGES)
        )
    )
    rows.reverse()
    return "\n".join(f"{'Customer' if m.sender == 'visitor' else 'AI'}: {m.text[:MAX_MESSAGE_CHARS]}" for m in rows)


def notify_team_of_lead(db: Session, lead: Lead | None) -> bool:
    """Send the alert once for this lead. Returns True if it was sent to at least one number."""
    settings = _settings()
    if settings is None or lead is None or lead.team_alert_sent_at is not None or not _has_details(lead):
        return False
    owner_email, numbers, template, language = settings

    owner = db.scalar(select(User).where(User.tenant_id == lead.tenant_id))
    if owner is None or owner.email.strip().lower() != owner_email:
        return False
    connection = db.scalar(
        select(WhatsAppConnection)
        .where(WhatsAppConnection.tenant_id == lead.tenant_id)
        .order_by(WhatsAppConnection.connected_at)
    )
    if connection is None:
        logger.warning("Team alert skipped for lead %s: no WhatsApp number connected.", lead.id)
        return False

    # Claim first so two replies finishing together cannot both send.
    claimed = db.execute(
        update(Lead)
        .where(Lead.id == lead.id, Lead.team_alert_sent_at.is_(None))
        .values(team_alert_sent_at=datetime.now(timezone.utc).replace(tzinfo=None))
    )
    db.commit()
    if claimed.rowcount != 1:
        return False

    conversation = db.get(Conversation, lead.conversation_id)
    agent = db.get(Agent, conversation.agent_id) if conversation else None
    params = [
        _param(CHANNEL_LABELS.get(lead.channel, lead.channel)),
        _param(lead.name),
        _param(lead.phone),
        _param(lead.email),
        _param(lead.lead_score or "Not scored yet"),
        _param(_details_and_summary(lead, agent)),
    ]
    transcript = _transcript(db, lead.conversation_id) if conversation else ""
    token = decrypt_token(connection.access_token)

    delivered = 0
    for number in numbers:
        try:
            send_whatsapp_template(
                phone_number_id=connection.phone_number_id, access_token=token, to=number,
                template_name=template, language=language, body_params=params,
            )
            delivered += 1
        except Exception:  # noqa: BLE001 -- one bad number must not stop the other
            logger.exception("Team alert template to %s failed for lead %s", number[-4:], lead.id)
            continue
        if transcript:
            try:
                send_whatsapp_text(
                    phone_number_id=connection.phone_number_id, access_token=token, to=number,
                    text=f"Conversation with {lead.name or lead.phone or 'this lead'}:\n\n{transcript}",
                )
            except Exception:  # noqa: BLE001 -- outside WhatsApp's 24h window this is expected to be refused
                logger.info("Team alert transcript to %s not delivered for lead %s", number[-4:], lead.id)

    if delivered == 0:
        # Nothing went out (e.g. template not approved yet): release the claim so the next message retries.
        db.execute(update(Lead).where(Lead.id == lead.id).values(team_alert_sent_at=None))
        db.commit()
        return False
    return True
