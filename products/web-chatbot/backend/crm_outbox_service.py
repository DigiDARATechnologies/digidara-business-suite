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
from sqlalchemy import select
from sqlalchemy.orm import Session

from crm_credentials_service import UnsafeEndpointError, resolve_crm_credentials, validate_safe_https_endpoint
from models import CrmOutboxEvent, Lead, Tenant

SOURCE_SYSTEM = "chatbot"
# Already in CRM's default INTEGRATION_ALLOWED_SOURCES -- no receiver-side
# change needed for this source, unlike voice_ai.
CRM_SOURCE = "chatbot"
DEFAULT_CRM_SERVICE = "Website Chat"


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
        value = (value or "").strip() if isinstance(value, str) else value
        if value and value not in already_covered:
            parts.append(f"{key}: {value}")
    return "\n".join(parts) or None


def _lead_service(lead: Lead) -> str:
    """Use the visitor's stated interest, never the tenant/company name."""
    for key, value in (lead.custom_fields or {}).items():
        normalized = "".join(character for character in str(key).lower() if character.isalnum())
        if any(token in normalized for token in ("service", "product", "course", "program", "interest")):
            cleaned = str(value or "").strip()
            if cleaned:
                return cleaned
    return DEFAULT_CRM_SERVICE


def _build_payload(tenant: Tenant, lead: Lead) -> dict:
    external_id = f"chatbot:lead:{lead.id}"
    return {
        "event_id": f"chatbot.lead.captured:{lead.id}",
        "event_type": "chatbot.lead.captured",
        "source_system": SOURCE_SYSTEM,
        "source": CRM_SOURCE,
        "external_id": external_id,
        "external_created_at": _iso_utc(lead.created_at),
        "tenant_id": tenant.id,
        "name": lead.name,
        "phone": lead.phone,
        "email": lead.email,
        "service": _lead_service(lead),
        "notes": _build_notes(lead),
    }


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


def deliver_pending(db: Session, limit: int = 20, tenant_id: str | None = None) -> int:
    """Attempt pending/failed events whose retry time has passed. Failures
    remain observable and retryable -- never silently dropped.

    Delivery is manual-trigger-only (no background worker calls this on a
    timer -- see main.py) -- a signed-in tenant user explicitly asks for a
    sync via POST /api/leads/sync-crm. `tenant_id`, when given, scopes
    delivery to that tenant only, so one tenant's manual "sync now" click
    can never push another tenant's data as a side effect.

    Credentials are resolved per-event from that event's own tenant_id
    (crm_credentials_service.resolve_crm_credentials) -- a tenant with its
    own stored CRM credentials uses those; one with none configured falls
    back to the shared env vars. This also means two tenants due for
    delivery in the same call can legitimately go to two different CRM
    endpoints.
    """
    now = datetime.now(timezone.utc)
    query = select(CrmOutboxEvent).where(CrmOutboxEvent.status.in_(["pending", "failed"]))
    if tenant_id is not None:
        query = query.where(CrmOutboxEvent.tenant_id == tenant_id)
    events = db.scalars(query.order_by(CrmOutboxEvent.created_at).limit(limit)).all()

    delivered = 0
    for event in events:
        if event.next_attempt_at is not None and event.next_attempt_at.replace(tzinfo=timezone.utc) > now:
            continue

        creds = resolve_crm_credentials(db, event.tenant_id)
        endpoint, api_key, secret = creds["endpoint"], creds["api_key"], creds["signing_secret"]
        if not (endpoint and api_key and secret):
            # Not configured for this event's tenant (no stored credential
            # and no shared env fallback) -- leave pending, untouched.
            continue

        try:
            # Re-validated immediately before every request, not just at
            # credential-save time, since a hostname's DNS record can
            # change between the two (DNS rebinding).
            validate_safe_https_endpoint(endpoint)
        except UnsafeEndpointError as exc:
            event.status = "failed"
            event.attempt_count += 1
            event.last_error = f"UnsafeEndpointError: {str(exc)[:300]}"
            backoff_minutes = min(60, 2 ** event.attempt_count)
            event.next_attempt_at = datetime.now(timezone.utc) + timedelta(minutes=backoff_minutes)
            db.add(event)
            continue

        body = event.payload_json.encode("utf-8")
        timestamp = str(int(time.time()))
        headers = {
            "Content-Type": "application/json",
            "X-CRM-API-Key": api_key,
            "X-CRM-Timestamp": timestamp,
            "X-CRM-Signature": _crm_signature(secret, timestamp, body),
            "Idempotency-Key": event.event_key,
        }
        try:
            response = httpx.post(endpoint, content=body, headers=headers, timeout=10)
            response.raise_for_status()
            event.status = "delivered"
            event.delivered_at = datetime.now(timezone.utc)
            event.last_error = None
            lead = db.get(Lead, event.lead_id)
            if lead is not None and lead.tenant_id == event.tenant_id:
                lead.crm_synced_at = datetime.now(timezone.utc)
                lead.crm_external_id = event.external_id
            delivered += 1
        except Exception as exc:  # noqa: BLE001 -- any failure just retries later
            event.status = "failed"
            event.attempt_count += 1
            event.last_error = f"{type(exc).__name__}: {str(exc)[:300]}"
            backoff_minutes = min(60, 2 ** event.attempt_count)
            event.next_attempt_at = datetime.now(timezone.utc) + timedelta(minutes=backoff_minutes)
        db.add(event)

    db.commit()
    return delivered
