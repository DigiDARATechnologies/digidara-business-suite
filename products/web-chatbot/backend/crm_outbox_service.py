"""Durable, idempotent delivery of captured leads to the CRM gateway.

Wire contract (CRM's routes/integrations.py::verify_request/normalize_payload,
confirmed working end-to-end for Voice AI on 2026-09-12):

    POST <CRM_INTEGRATION_URL>
    X-CRM-API-Key:     <CRM_INTEGRATION_API_KEY>
    X-CRM-Timestamp:   <unix seconds>
    X-CRM-Signature:   hex HMAC-SHA256(signing_secret, "{timestamp}.{raw_body}")

The signed body is the exact raw JSON persisted in
crm_outbox_events.payload_json, so what was authorized is what is retried.

CRM credentials are resolved per-tenant via crm_credentials_service:
a tenant with its own stored endpoint/api_key/signing_secret uses those;
a tenant with none configured falls back to the shared CRM_INTEGRATION_URL/
API_KEY/SIGNING_SECRET env vars (same names Voice AI's env fallback also
uses), so a single-CRM-customer deployment keeps working unchanged.

Deliberately does NOT send `lead_category` -- Voice AI's and WhatsApp's
senders both hardcoded it to "course", silently mislabeling every
non-course lead. CRM's own normalize_payload() already infers a sensible
category from what's actually present; omitting the field lets it do
that instead of guessing here.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select, update, or_, and_, func
from sqlalchemy.orm import Session

from crm_credentials_service import UnsafeEndpointError, resolve_crm_credentials, validate_safe_https_endpoint
from models import CrmOutboxEvent, Lead, Tenant, Message
from crm_acceptance import acceptance

SOURCE_SYSTEM = "chatbot"
MAX_ATTEMPTS = 8
CRM_SOURCE = "chatbot"
SYNC_CHANNELS = {
    "chatbot": ("website", "widget", "chatbot"),
    "whatsapp": ("whatsapp",),
    "instagram": ("instagram",),
    "messenger": ("messenger",),
}


def channel_values(channel):
    if channel not in SYNC_CHANNELS:
        raise ValueError("Unknown Automation sync channel")
    return SYNC_CHANNELS[channel]


def filter_event_channel(query, channel):
    if channel is None:
        return query
    return query.join(Lead, and_(Lead.id == CrmOutboxEvent.lead_id,
                                Lead.tenant_id == CrmOutboxEvent.tenant_id)).where(
        Lead.channel.in_(channel_values(channel)))


SYNC_TIERS = ("hot", "warm", "cold", "unrated", "not_chatted")


def normalize_tiers(tiers):
    if tiers is None:
        return None
    if not isinstance(tiers, list) or not tiers or any(not isinstance(t, str) or t not in SYNC_TIERS for t in tiers):
        raise ValueError("Choose at least one valid lead group")
    return [t for t in SYNC_TIERS if t in tiers]


def tier_predicate(tiers):
    selected = normalize_tiers(tiers)
    if selected is None:
        from sqlalchemy import true
        return true()
    chatted = select(Message.id).where(
        Message.tenant_id == Lead.tenant_id,
        Message.conversation_id == Lead.conversation_id,
        Message.sender == "visitor").exists()
    scored = []
    for key, value in (("hot", "Hot"), ("warm", "Warm"), ("cold", "Cold")):
        if key in selected:
            scored.append(Lead.lead_score == value)
    if "unrated" in selected:
        scored.append(Lead.lead_score.is_(None))
    groups = [and_(chatted, or_(*scored))] if scored else []
    if "not_chatted" in selected:
        groups.append(~chatted)
    return or_(*groups)


def ready_event_predicate():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return and_(CrmOutboxEvent.status.in_(["pending", "failed"]),
        or_(CrmOutboxEvent.next_attempt_at.is_(None), CrmOutboxEvent.next_attempt_at <= now),
        or_(CrmOutboxEvent.claim_token.is_(None), CrmOutboxEvent.claim_until <= now))


def channel_summary(db, tenant_id, channel):
    has_event = select(CrmOutboxEvent.id).where(CrmOutboxEvent.lead_id == Lead.id,
        CrmOutboxEvent.tenant_id == Lead.tenant_id).exists()
    ready = select(CrmOutboxEvent.id).where(CrmOutboxEvent.lead_id == Lead.id,
        CrmOutboxEvent.tenant_id == Lead.tenant_id, ready_event_predicate()).exists()
    valid_phone = and_(Lead.phone.is_not(None), func.trim(Lead.phone) != "")
    candidate = or_(ready, and_(~has_event, Lead.crm_synced_at.is_(None), valid_phone))
    base = select(func.count()).select_from(Lead).where(Lead.tenant_id == tenant_id,
        Lead.channel.in_(channel_values(channel)))
    counts = {tier: int(db.scalar(base.where(candidate, tier_predicate([tier]))) or 0) for tier in SYNC_TIERS}
    counts["total"] = sum(counts.values())
    counts["missing_phone"] = int(db.scalar(base.where(~has_event, Lead.crm_synced_at.is_(None), ~valid_phone)) or 0)
    return counts


def enqueue_unqueued_channel_leads(db, tenant_id, channel, tiers=None):
    """A manual channel sync can recover saved leads whose enqueue was missed."""
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise ValueError("Unknown Automation workspace")
    has_event = select(CrmOutboxEvent.id).where(
        CrmOutboxEvent.lead_id == Lead.id,
        CrmOutboxEvent.tenant_id == Lead.tenant_id).exists()
    leads = db.scalars(select(Lead).where(
        Lead.tenant_id == tenant_id, Lead.channel.in_(channel_values(channel)),
        Lead.crm_synced_at.is_(None), ~has_event,
        Lead.phone.is_not(None), func.trim(Lead.phone) != "", tier_predicate(tiers)).order_by(Lead.created_at, Lead.id)).all()
    for lead in leads:
        enqueue_lead(db, tenant, lead)




def _iso_utc(value: datetime | None) -> str | None:
    if not value:
        return None
    return value.isoformat() + ("" if value.tzinfo else "Z")


def _build_notes(lead: Lead) -> str | None:
    """Custom answers only -- name/email/phone already travel as their own
    payload fields, so repeating them here would just be noise in CRM's
    notes column (confirmed via a real capture: the default field set uses
    exactly these three keys, so without this filter every lead's notes
    would just restate its own name/email/phone)."""
    already_covered = {(lead.name or "").strip(), (lead.email or "").strip(), (lead.phone or "").strip()}
    parts: list[str] = []
    for key, value in (lead.custom_fields or {}).items():
        if value is None:
            continue
        # JSON capture answers and historical CRM metadata can contain nested
        # objects/lists. Serialize before set membership (dict/list are unhashable)
        # and retain every value rather than dropping the migration history.
        if isinstance(value, (dict, list)):
            rendered = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
        else:
            rendered = str(value).strip()
        if rendered and rendered not in already_covered:
            label = "Legacy CRM migration history" if key == "legacy_migration" else key
            parts.append(f"{label}: {rendered}")
    if lead.conversation_summary:
        parts.append("Conversation summary: " + lead.conversation_summary)
    return "\n".join(parts) or None


def _build_payload(tenant: Tenant, lead: Lead) -> dict:
    external_id = f"chatbot:lead:{lead.id}"
    payload = {
        "event_id": f"chatbot.lead.captured:{lead.id}",
        "event_type": "chatbot.lead.captured",
        "source_system": SOURCE_SYSTEM,
        "source": CRM_SOURCE,
        "external_id": external_id,
        "external_created_at": _iso_utc(lead.created_at),
        "tenant_id": tenant.id,
        "channel": lead.channel,
        "name": lead.name,
        "phone": lead.phone,
        "email": lead.email,
        "service": tenant.name or "Website Chat",
        "notes": _build_notes(lead),
    }
    # Only promote unambiguous historical enquiry data; never choose one of
    # several old opportunities or translate old owner/status IDs into CRM writes.
    history = (lead.custom_fields or {}).get("legacy_migration")
    if isinstance(history, dict) and history.get("migration") == "old-crm-20261014":
        payload["lead_form_key"] = "historical_import"
    records = history.get("old_crm_records", []) if isinstance(history, dict) else []
    if isinstance(records, list) and len(records) == 1 and isinstance(records[0], dict):
        old = records[0]
        for key in ("lead_category", "course_name", "internship_name", "business_name",
                    "business_requirement", "qualification", "program_duration", "city"):
            if isinstance(old.get(key), str) and old[key].strip():
                payload[key] = old[key].strip()
        if isinstance(old.get("service"), str) and old["service"].strip():
            payload["service"] = old["service"].strip()
    return payload


def enqueue_lead(db: Session, tenant: Tenant, lead: Lead) -> str | None:
    """Persist before delivery; re-capturing the same lead cannot create a
    second event. Returns the new event id, or None if skipped (no phone --
    CRM requires one, so enqueueing would just retry forever)."""
    if lead.tenant_id != tenant.id:
        # Defense in depth: this should be structurally impossible given how
        # callers resolve tenant and lead together (both come from the same
        # widget-key-resolved tenant), but never let a mismatch silently
        # write a cross-tenant outbox event -- fail safely instead.
        raise ValueError(f"Lead {lead.id} belongs to tenant {lead.tenant_id}, not {tenant.id}")
    if not (lead.phone or "").strip():
        return None

    event_key = f"chatbot.lead.captured:{lead.id}"
    existing = db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.event_key == event_key))
    if existing is not None:
        return existing.id

    payload = _build_payload(tenant, lead)
    event = CrmOutboxEvent(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        lead_id=lead.id,
        event_key=event_key,
        event_type="chatbot.lead.captured",
        external_id=f"chatbot:lead:{lead.id}",
        payload_json=json.dumps(payload, ensure_ascii=False),
        status="pending",
    )
    db.add(event)
    db.commit()
    return event.id


def _crm_signature(secret: str, timestamp: str, body: bytes) -> str:
    """CRM receiver contract: HMAC-SHA256 over "timestamp." + raw body bytes."""
    signed = timestamp.encode("utf-8") + b"." + body
    return hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()


def _claim_event(db: Session, event: CrmOutboxEvent) -> str | None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    token = uuid.uuid4().hex
    changed = db.execute(update(CrmOutboxEvent).where(
        CrmOutboxEvent.id == event.id, CrmOutboxEvent.tenant_id == event.tenant_id,
        CrmOutboxEvent.status.in_(["pending", "failed"]),
        or_(CrmOutboxEvent.claim_token.is_(None), CrmOutboxEvent.claim_until <= now),
        or_(CrmOutboxEvent.next_attempt_at.is_(None), CrmOutboxEvent.next_attempt_at <= now),
    ).values(claim_token=token, claim_until=now + timedelta(minutes=5)), execution_options={"synchronize_session": False}).rowcount
    db.commit()
    if changed != 1:
        return None
    db.refresh(event)
    return token


def _record_result(db: Session, event: CrmOutboxEvent, token: str, status: str, reason: str | None, result: dict, stats: dict | None) -> bool:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    attempts = event.attempt_count + (status != "accepted")
    outcome = "delivered" if status == "accepted" else "rejected" if status == "skipped" else "gave_up" if attempts >= MAX_ATTEMPTS else "failed"
    values = dict(status=outcome, attempt_count=attempts, claim_token=None, claim_until=None,
                  last_error=None if status == "accepted" else f"{status}: {reason}",
                  next_attempt_at=now + timedelta(minutes=min(60,2**min(attempts,6))) if outcome == "failed" else None)
    if status == "accepted":
        values["delivered_at"] = now
    changed = db.execute(update(CrmOutboxEvent).where(CrmOutboxEvent.id == event.id, CrmOutboxEvent.tenant_id == event.tenant_id,
        CrmOutboxEvent.claim_token == token).values(**values), execution_options={"synchronize_session":False}).rowcount
    if changed == 1 and status == "accepted":
        db.execute(update(Lead).where(Lead.id == event.lead_id, Lead.tenant_id == event.tenant_id).values(crm_synced_at=now, crm_external_id=event.external_id))
    db.commit()
    if changed == 1 and stats is not None:
        stats["accepted" if outcome == "delivered" else outcome] += 1
        if status == "accepted" and not result.get("replayed"):
            stats["created"] += int(bool(result.get("created")))
            stats["updated"] += int(bool(result.get("updated")))
    return changed == 1 and status == "accepted"


def deliver_pending(db: Session, limit: int = 20, tenant_id: str | None = None, deadline: float | None = None, stats: dict | None = None, event_ids: list | None = None, channel: str | None = None) -> int:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    query = select(CrmOutboxEvent).where(CrmOutboxEvent.status.in_(["pending","failed"]),
        or_(CrmOutboxEvent.next_attempt_at.is_(None), CrmOutboxEvent.next_attempt_at <= now),
        or_(CrmOutboxEvent.claim_token.is_(None), CrmOutboxEvent.claim_until <= now))
    if tenant_id is not None:
        query = query.where(CrmOutboxEvent.tenant_id == tenant_id)
    if event_ids is not None:
        query = query.where(CrmOutboxEvent.id.in_(event_ids))
    query = filter_event_channel(query, channel)
    events = db.scalars(query.order_by(CrmOutboxEvent.created_at, CrmOutboxEvent.id).limit(limit)).all()
    delivered = 0
    for event in events:
        if deadline is not None and time.monotonic() >= deadline:
            break
        creds = resolve_crm_credentials(db, event.tenant_id)
        endpoint,key,secret = creds["endpoint"],creds["api_key"],creds["signing_secret"]
        if not (endpoint and key and secret):
            continue
        token = _claim_event(db,event)
        if not token:
            continue
        if event.attempt_count >= MAX_ATTEMPTS:
            _record_result(db,event,token,"failed","Retry limit reached",{},stats)
            continue
        try:
            validate_safe_https_endpoint(endpoint)
            body = event.payload_json.encode("utf-8")
            timestamp = str(int(time.time()))
            response = httpx.post(endpoint,content=body,headers={"Content-Type":"application/json","X-CRM-API-Key":key,
                "X-CRM-Timestamp":timestamp,"X-CRM-Signature":_crm_signature(secret,timestamp,body),"Idempotency-Key":event.event_key},
                timeout=10,follow_redirects=False)
            status,reason,result = acceptance(response,event.event_key)
        except Exception as exc:
            status,reason,result = "failed", "Delivery error: " + type(exc).__name__, {}
        delivered += int(_record_result(db,event,token,status,reason,result,stats))
    return delivered


def sync_tenant(db: Session, tenant_id: str, progress=None, channel: str | None = None, tiers=None) -> dict:
    """Attempt the complete click-time queue once, without a time cutoff."""
    tiers = normalize_tiers(tiers)
    stats = {key:0 for key in ("accepted","rejected","failed","gave_up","created","updated")}
    if channel is not None:
        enqueue_unqueued_channel_leads(db, tenant_id, channel, tiers=tiers)
    snapshot = select(CrmOutboxEvent.id).where(
        CrmOutboxEvent.tenant_id == tenant_id,
        CrmOutboxEvent.status.in_(["pending","failed"])
    )
    snapshot = filter_event_channel(snapshot, channel)
    if tiers is not None:
        if channel is None:
            snapshot = snapshot.join(Lead, and_(Lead.id == CrmOutboxEvent.lead_id, Lead.tenant_id == CrmOutboxEvent.tenant_id))
        snapshot = snapshot.where(tier_predicate(tiers), ready_event_predicate())
    event_ids = list(db.scalars(snapshot.order_by(CrmOutboxEvent.created_at, CrmOutboxEvent.id)).all())
    delivered = 0
    if progress:
        progress({"delivered":0,"processed":0,"total":len(event_ids),**stats})
    for offset in range(0, len(event_ids), 20):
        delivered += deliver_pending(db, tenant_id=tenant_id, stats=stats,
                                     event_ids=event_ids[offset:offset + 20], channel=channel)
        if progress:
            progress({"delivered":delivered,"processed":min(offset + 20,len(event_ids)),"total":len(event_ids),**stats})
    remaining_query = select(func.count()).select_from(CrmOutboxEvent).where(
        CrmOutboxEvent.tenant_id == tenant_id, CrmOutboxEvent.status.in_(["pending", "failed"]))
    remaining_query = filter_event_channel(remaining_query, channel)
    remaining = db.scalar(remaining_query)
    selected_query = remaining_query
    if tiers is not None:
        if channel is None:
            selected_query = selected_query.join(Lead, and_(Lead.id == CrmOutboxEvent.lead_id, Lead.tenant_id == CrmOutboxEvent.tenant_id))
        selected_query = selected_query.where(tier_predicate(tiers))
    remaining_selected = int(db.scalar(selected_query) or 0)
    missing_query = select(func.count()).select_from(Lead).where(
        Lead.tenant_id == tenant_id, Lead.crm_synced_at.is_(None),
        or_(Lead.phone.is_(None), func.trim(Lead.phone) == ""))
    if channel is not None:
        missing_query = missing_query.where(Lead.channel.in_(channel_values(channel)))
    return {"delivered":delivered,"remaining":int(remaining or 0),
            "remaining_selected":remaining_selected,"missing_phone":int(db.scalar(missing_query) or 0),**stats}
