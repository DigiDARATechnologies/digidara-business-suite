"""WhatsApp alerts to the company's own team about new leads, on every channel.

Two alerts per lead, each an approved WhatsApp message template (WhatsApp only allows free text to someone
who messaged the number in the last 24 hours):

1. Instant alert (TEAM_ALERT_TEMPLATE, six body variables: channel, name, phone, email, score, details) as
   soon as the lead exists with a name, phone or email -- before the bot asks for anything else, so the
   team can follow up even if the customer never finishes the chat.
2. Summary alert (TEAM_ALERT_SUMMARY_TEMPLATE, four body variables: name, phone, channel, summary) once
   the customer has been quiet for TEAM_ALERT_SUMMARY_DELAY_MINUTES. A background loop finds these.

Off unless TEAM_ALERT_TENANT_EMAIL and TEAM_ALERT_NUMBERS are both set, and only ever for the tenant that
owns that login email -- other customers' leads are never forwarded. Each alert goes out once per lead
(leads.team_alert_sent_at / team_summary_sent_at, claimed atomically). Best effort: a failure is logged
and never breaks the chat.
"""
from __future__ import annotations

import logging
import os
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from crypto_utils import decrypt_token
from database import SessionLocal
from lead_capture import active_fields
from models import Agent, Conversation, Lead, Message, User, WhatsAppConnection
from whatsapp_client import send_whatsapp_template

logger = logging.getLogger("digidara.team_alert")

CHANNEL_LABELS = {"widget": "Website chatbot", "whatsapp": "WhatsApp", "instagram": "Instagram", "messenger": "Messenger"}
MAX_PARAM_CHARS = 900
# A chat whose customer only ever sent one message ("hi") has nothing worth summarising.
MIN_VISITOR_MESSAGES_FOR_SUMMARY = 2
# Leads quiet for longer than this are not summarised (e.g. old leads when the feature is first switched on).
SUMMARY_MAX_AGE = timedelta(hours=24)
SUMMARY_LOOP_SECONDS = 60


@dataclass(frozen=True)
class _Settings:
    owner_email: str
    numbers: list[str]
    template: str
    language: str
    summary_template: str
    summary_delay: timedelta


def _settings() -> _Settings | None:
    email = os.environ.get("TEAM_ALERT_TENANT_EMAIL", "").strip().lower()
    numbers = [re.sub(r"\D", "", n) for n in os.environ.get("TEAM_ALERT_NUMBERS", "").split(",")]
    numbers = [n for n in numbers if n]
    if not email or not numbers:
        return None
    try:
        delay_minutes = float(os.environ.get("TEAM_ALERT_SUMMARY_DELAY_MINUTES") or 5)
    except ValueError:
        delay_minutes = 5
    return _Settings(
        owner_email=email,
        numbers=numbers,
        template=os.environ.get("TEAM_ALERT_TEMPLATE", "new_lead_alert").strip(),
        language=os.environ.get("TEAM_ALERT_TEMPLATE_LANG", "en").strip(),
        summary_template=os.environ.get("TEAM_ALERT_SUMMARY_TEMPLATE", "lead_summary_alert").strip(),
        summary_delay=timedelta(minutes=delay_minutes),
    )


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _param(value: object, limit: int = MAX_PARAM_CHARS) -> str:
    """Template variables may not be empty or contain newlines, tabs or 4+ spaces."""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit] or "Not provided"


def _has_details(lead: Lead) -> bool:
    return bool(lead.name or lead.phone or lead.email or lead.lead_score or lead.custom_fields)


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


def _owner_tenant_id(db: Session, settings: _Settings) -> str | None:
    return db.scalar(select(User.tenant_id).where(func.lower(User.email) == settings.owner_email))


def _is_owner_lead(db: Session, settings: _Settings, lead: Lead) -> bool:
    return lead.tenant_id == _owner_tenant_id(db, settings)


def _connection(db: Session, tenant_id: str) -> WhatsAppConnection | None:
    return db.scalar(
        select(WhatsAppConnection)
        .where(WhatsAppConnection.tenant_id == tenant_id)
        .order_by(WhatsAppConnection.connected_at)
    )


def _send_to_team(connection: WhatsAppConnection, settings: _Settings, template: str, params: list[str], what: str,
                  lead_id: str) -> int:
    token = decrypt_token(connection.access_token)
    delivered = 0
    for number in settings.numbers:
        try:
            send_whatsapp_template(
                phone_number_id=connection.phone_number_id, access_token=token, to=number,
                template_name=template, language=settings.language, body_params=params,
            )
            delivered += 1
        except Exception:  # noqa: BLE001 -- one bad number must not stop the other
            logger.exception("Team %s to %s failed for lead %s", what, number[-4:], lead_id)
    return delivered


def _claim(db: Session, lead_id: str, column) -> bool:
    """Mark the alert as sent before sending, so two workers finishing together cannot both send."""
    claimed = db.execute(update(Lead).where(Lead.id == lead_id, column.is_(None)).values({column: _utcnow()}))
    db.commit()
    return claimed.rowcount == 1


def _release(db: Session, lead_id: str, column) -> None:
    """Nothing went out (e.g. template not approved yet): clear the claim so a later attempt retries."""
    db.execute(update(Lead).where(Lead.id == lead_id).values({column: None}))
    db.commit()


# --------------------------------------------------------------------------
# 1. Instant alert
# --------------------------------------------------------------------------

def notify_team_of_lead(db: Session, lead: Lead | None) -> bool:
    """Send the instant alert once for this lead. Returns True if it reached at least one number."""
    settings = _settings()
    if settings is None or lead is None or lead.team_alert_sent_at is not None or not _has_details(lead):
        return False
    if not _is_owner_lead(db, settings, lead):
        return False
    connection = _connection(db, lead.tenant_id)
    if connection is None:
        logger.warning("Team alert skipped for lead %s: no WhatsApp number connected.", lead.id)
        return False
    if not _claim(db, lead.id, Lead.team_alert_sent_at):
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
    if _send_to_team(connection, settings, settings.template, params, "alert", lead.id) == 0:
        _release(db, lead.id, Lead.team_alert_sent_at)
        return False
    return True


def queue_team_alert(db: Session, lead: Lead | None) -> bool:
    """Send the instant alert in the background, so the customer's reply is never delayed.

    Cheap checks run here; only the configured company's new leads commit and start a thread. Returns
    True if an alert was queued.
    """
    settings = _settings()
    if settings is None or lead is None or lead.team_alert_sent_at is not None or not _has_details(lead):
        return False
    if not _is_owner_lead(db, settings, lead):
        return False
    db.commit()  # the background thread reads the lead from its own session
    threading.Thread(target=_alert_in_background, args=(lead.id,), name="team-alert", daemon=True).start()
    return True


def _alert_in_background(lead_id: str) -> None:
    try:
        with SessionLocal() as db:
            notify_team_of_lead(db, db.get(Lead, lead_id))
    except Exception:  # noqa: BLE001 -- a failed team alert must never surface anywhere
        logger.exception("Team alert failed for lead %s", lead_id)


# --------------------------------------------------------------------------
# 2. Summary alert, once the customer has gone quiet
# --------------------------------------------------------------------------

def due_summary_leads(db: Session, settings: _Settings, now: datetime | None = None) -> list[Lead]:
    """The company's leads that got the instant alert, have no summary alert yet, and whose customer
    sent at least two messages and nothing in the last `summary_delay`."""
    tenant_id = _owner_tenant_id(db, settings)
    if tenant_id is None:
        return []
    now = now or _utcnow()
    visitor_stats = (
        select(
            Message.conversation_id.label("conversation_id"),
            func.max(Message.created_at).label("last_at"),
            func.count().label("visitor_messages"),
        )
        .where(Message.tenant_id == tenant_id, Message.sender == "visitor")
        .group_by(Message.conversation_id)
        .subquery()
    )
    return list(
        db.scalars(
            select(Lead)
            .join(visitor_stats, visitor_stats.c.conversation_id == Lead.conversation_id)
            .where(
                Lead.tenant_id == tenant_id,
                Lead.team_alert_sent_at.is_not(None),
                Lead.team_summary_sent_at.is_(None),
                visitor_stats.c.visitor_messages >= MIN_VISITOR_MESSAGES_FOR_SUMMARY,
                visitor_stats.c.last_at <= now - settings.summary_delay,
                visitor_stats.c.last_at >= now - SUMMARY_MAX_AGE,
            )
        )
    )


def _ensure_summary(db: Session, lead: Lead, conversation: Conversation, agent: Agent | None) -> None:
    """Write the AI summary if it is missing or older than the latest message. Skipped (no AI call) when
    it is already current, so retries after a failed send cost nothing."""
    if agent is None:
        return
    total = db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == conversation.id)) or 0
    if lead.conversation_summary and (lead.summary_message_count or 0) >= total:
        return
    from ai_engine import llm_summarize  # ai_engine imports this module
    from lead_summary import refresh_lead_summary

    try:
        refresh_lead_summary(db, agent, conversation, lead, llm_summarize, force=True)
    except Exception:  # noqa: BLE001 -- send the alert without a summary rather than not at all
        db.rollback()
        logger.exception("Summary for team alert failed for lead %s", lead.id)


def send_summary_alert(db: Session, lead: Lead) -> bool:
    """Send the summary alert once for this lead. Returns True if it reached at least one number."""
    settings = _settings()
    if settings is None or not settings.summary_template or lead.team_summary_sent_at is not None:
        return False
    if not _is_owner_lead(db, settings, lead):
        return False
    connection = _connection(db, lead.tenant_id)
    conversation = db.get(Conversation, lead.conversation_id)
    if connection is None or conversation is None:
        return False
    if not _claim(db, lead.id, Lead.team_summary_sent_at):
        return False

    _ensure_summary(db, lead, conversation, db.get(Agent, conversation.agent_id))
    db.refresh(lead)
    summary = lead.conversation_summary or lead.lead_score_reason or "No summary yet. See the conversation in the dashboard."
    params = [
        _param(lead.name),
        _param(lead.phone),
        _param(CHANNEL_LABELS.get(lead.channel, lead.channel)),
        _param(summary),
    ]
    if _send_to_team(connection, settings, settings.summary_template, params, "summary alert", lead.id) == 0:
        _release(db, lead.id, Lead.team_summary_sent_at)
        return False
    return True


def send_due_summaries(db: Session, now: datetime | None = None) -> int:
    """One pass of the background loop. Returns how many summary alerts went out."""
    settings = _settings()
    if settings is None or not settings.summary_template:
        return 0
    sent = 0
    for lead in due_summary_leads(db, settings, now):
        try:
            sent += send_summary_alert(db, lead)
        except Exception:  # noqa: BLE001 -- one bad lead must not stop the rest
            db.rollback()
            logger.exception("Summary alert failed for lead %s", lead.id)
    return sent


_stop = threading.Event()


def _summary_loop() -> None:
    while not _stop.wait(SUMMARY_LOOP_SECONDS):
        try:
            with SessionLocal() as db:
                send_due_summaries(db)
        except Exception:  # noqa: BLE001 -- keep the loop alive through DB hiccups
            logger.exception("Team summary loop pass failed")


def start_summary_worker() -> threading.Thread | None:
    """Started once at app startup; does nothing unless team alerts are configured."""
    settings = _settings()
    if settings is None or not settings.summary_template:
        return None
    _stop.clear()
    thread = threading.Thread(target=_summary_loop, name="team-summary-alerts", daemon=True)
    thread.start()
    return thread


def stop_summary_worker() -> None:
    _stop.set()
