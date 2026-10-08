"""Lead upsert shared by every channel (used by the AI engine's save_lead tool).

Validation reuses lead_validation.py (the same rules the public capture
endpoint applies); CRM delivery reuses crm_outbox_service.enqueue_lead.
"""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from crm_outbox_service import enqueue_lead
from lead_validation import is_valid_email, is_valid_name, looks_like_question, normalize_phone
from models import Conversation, Lead, Tenant

logger = logging.getLogger("digidara.leads")

VALID_SCORES = {"Hot", "Warm", "Cold"}


def get_or_create_lead(db: Session, tenant_id: str, conversation: Conversation, channel: str) -> Lead:
    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id, Lead.tenant_id == tenant_id))
    if lead is None:
        lead = Lead(tenant_id=tenant_id, conversation_id=conversation.id, channel=channel, stage="New")
        db.add(lead)
        db.flush()
    return lead


def apply_lead_details(
    db: Session,
    tenant: Tenant,
    lead: Lead,
    *,
    name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    interest: str | None = None,
    intent_score: str | None = None,
    notes: str | None = None,
) -> dict:
    """Validate and merge details into the lead. Returns {"saved": {...}, "rejected": {...}}
    so the model can tell the visitor what to correct."""
    saved: dict[str, str] = {}
    rejected: dict[str, str] = {}

    if name and name.strip():
        value = name.strip()
        if is_valid_name(value) and not looks_like_question(value):
            lead.name = value
            saved["name"] = value
        else:
            rejected["name"] = "does not look like a person's name"
    if email and email.strip():
        value = email.strip()
        if is_valid_email(value):
            lead.email = value
            saved["email"] = value
        else:
            rejected["email"] = "not a valid email address"
    if phone and phone.strip():
        normalized = normalize_phone(phone)
        if normalized:
            lead.phone = normalized
            saved["phone"] = normalized
        else:
            rejected["phone"] = "not a valid phone number"
    custom = dict(lead.custom_fields or {})
    if interest and interest.strip():
        custom["interest"] = interest.strip()[:500]
        saved["interest"] = custom["interest"]
    if custom != (lead.custom_fields or {}):
        lead.custom_fields = custom
    if intent_score in VALID_SCORES:
        lead.lead_score = intent_score
        saved["intent_score"] = intent_score
    if notes and notes.strip():
        lead.lead_score_reason = notes.strip()[:1000]
        saved["notes"] = lead.lead_score_reason

    if saved:
        db.flush()
        try:
            enqueue_lead(db, tenant, lead)  # no-op until the lead has a phone; idempotent
        except Exception:  # noqa: BLE001 -- CRM problems must never break the chat
            logger.exception("CRM outbox enqueue failed for lead %s", lead.id)
    return {"saved": saved, "rejected": rejected}
