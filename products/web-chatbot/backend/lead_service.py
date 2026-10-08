"""Lead upsert shared by every channel (used by the AI engine's save_lead tool).

Validation reuses lead_validation.py (the same rules the public capture
endpoint applies); CRM delivery reuses crm_outbox_service.enqueue_lead.
"""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from crm_outbox_service import enqueue_lead
from lead_validation import DEFAULT_PHONE_REGION, validate_field_value
from models import Agent, Conversation, Lead, Tenant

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
    fields: dict | None = None,
    agent: Agent | None = None,
) -> dict:
    """Validate and merge details into the lead. Returns {"saved": {...}, "rejected": {...}}
    so the model can tell the visitor what to correct."""
    saved: dict[str, str] = {}
    rejected: dict[str, str] = {}

    region = (agent.phone_region if agent is not None else None) or DEFAULT_PHONE_REGION

    if name and name.strip():
        clean, error = validate_field_value("text", name, "Name", region)
        if clean:
            lead.name = clean
            saved["name"] = clean
        else:
            rejected["name"] = error
    if email and email.strip():
        clean, error = validate_field_value("email", email, "Email", region)
        if clean:
            lead.email = clean
            saved["email"] = clean
        else:
            rejected["email"] = error
    if phone and phone.strip():
        clean, error = validate_field_value("phone", phone, "Phone", region)
        if clean:
            lead.phone = clean
            saved["phone"] = clean
        else:
            rejected["phone"] = error
    custom = dict(lead.custom_fields or {})

    # The business's own fields (text / email / phone / number), each checked by its configured type.
    if fields and agent is not None:
        from lead_capture import active_fields

        configured = active_fields(agent)
        lookup = {str(f.get("label", "")).strip().lower(): f for f in configured}
        lookup.update({str(f.get("key", "")).strip().lower(): f for f in configured})
        for given_label, raw in fields.items():
            field = lookup.get(str(given_label).strip().lower())
            if field is None or raw is None or not str(raw).strip():
                continue
            label = field.get("label") or field.get("key")
            ftype = field.get("type", "text")
            clean, error = validate_field_value(ftype, str(raw), label, region)
            if clean is None:
                rejected[label] = error
                continue
            custom[field["key"]] = clean
            saved[label] = clean
            if ftype == "email":
                lead.email = clean
            elif ftype == "phone":
                lead.phone = clean
            elif ftype == "text" and "name" in label.lower() and not lead.name:
                lead.name = clean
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
