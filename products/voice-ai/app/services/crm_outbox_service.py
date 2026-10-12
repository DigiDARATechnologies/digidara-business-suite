"""Durable, idempotent delivery of completed Voice calls to the CRM gateway.

Wire contract (see docs/integration/INTEGRATION_CONTRACTS.md):

    POST <per-tenant CRM endpoint>
    X-CRM-API-Key:     <CRM_INTEGRATION_API_KEY>
    X-CRM-Timestamp:   <unix seconds>
    X-CRM-Signature:   hex HMAC-SHA256(signing_secret, "{timestamp}.{raw_body}")
    Idempotency-Key:   voice.call.completed:<call_log_id>

The signed body is the exact raw JSON persisted in
crm_outbox_events.payload_json, so what was authorized is what is retried.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from datetime import datetime
from typing import Any

import requests

from app.services.tenant_credentials_service import (
    UnsafeEndpointError,
    resolve_crm_credentials,
    validate_safe_https_endpoint,
)

SOURCE_SYSTEM = "voice_ai"
# CRM's existing user-facing acquisition-source vocabulary is
# website|chatbot|whatsapp|email|inperson (routes/integrations.py SOURCES).
# An inbound voice call is a live conversation, so it maps to `inperson`;
# no new source value was invented (INTEGRATION_CONTRACTS.md rule).
CRM_SOURCE = "inperson"


def _iso_utc(value: Any) -> str | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.isoformat() + ("" if value.tzinfo else "Z")
    return str(value)


def _fetch_customer(db: Any, tenant_id: Any, customer_id: Any) -> dict | None:
    cursor = db.cursor()
    cursor.execute(
        "SELECT name, email, phone, investigated_course, internship_or_course "
        "FROM customers WHERE id=%s AND tenant_id=%s",
        (customer_id, tenant_id),
    )
    return cursor.fetchone()


def _build_payload(customer: dict, call_log: dict) -> dict:
    event_key = f"voice.call.completed:{call_log['id']}"
    investigated_course = (customer.get("investigated_course") or "").strip()
    internship_or_course = (customer.get("internship_or_course") or "").strip()
    # CRM's lead_category is course|internship|business (routes/integrations.py
    # CATEGORIES). Voice AI's customer record only distinguishes course vs.
    # internship today -- there is no business-enquiry signal captured on a
    # call yet, so that case isn't detected here and still falls through to
    # "course" (unchanged behaviour, not a regression: previously *every*
    # call was hardcoded to "course" regardless of this field).
    lead_category = "internship" if "internship" in internship_or_course.lower() else "course"
    return {
        # Envelope
        "event_id": event_key,
        "event_type": "voice.call.completed",
        "source_system": SOURCE_SYSTEM,
        "source": CRM_SOURCE,
        "external_id": f"voice-ai:call:{call_log['id']}",
        "external_created_at": _iso_utc(
            call_log.get("updated_at") or call_log.get("created_at")
        ),
        "tenant_id": call_log["tenant_id"],
        "call_reference": call_log.get("provider_call_id") or call_log.get("call_sid"),
        # Customer identity from the Voice customer record (never the transcript).
        "name": customer["name"],
        "phone": customer["phone"],
        "email": customer.get("email") or None,
        "service": investigated_course or internship_or_course or "Voice Call",
        "lead_category": lead_category,
        "course_name": investigated_course or None,
        # Call / qualification context; CRM folds these into lead notes.
        "qualification_summary": call_log.get("quick_summary") or call_log.get("summary"),
        "summary": call_log.get("summary"),
        "lead_score": call_log.get("lead_score"),
        "outcome": call_log.get("outcome"),
        "followup_required": bool(call_log.get("followup_required")),
        "followup_date": _iso_utc(call_log.get("followup_date")),
    }


def enqueue_completed_call(db: Any, call_log: dict) -> int:
    """Persist before delivery; duplicate finalization cannot create a second event."""
    customer = _fetch_customer(db, call_log["tenant_id"], call_log["customer_id"])
    if not customer or not (customer.get("phone") or "").strip():
        # CRM cannot create a lead without a phone (phone is required), so
        # enqueueing would retry forever; skip and keep the call local.
        print(
            f"[CRM outbox] customer {call_log.get('customer_id')} missing or "
            "has no phone; completed call not enqueued to CRM"
        )
        return 0
    event_key = f"voice.call.completed:{call_log['id']}"
    external_id = f"voice-ai:call:{call_log['id']}"
    payload = _build_payload(customer, call_log)
    cursor = db.cursor()
    cursor.execute(
        """INSERT IGNORE INTO crm_outbox_events
           (tenant_id,event_key,event_type,external_id,payload_json,status)
           VALUES (%s,%s,'voice.call.completed',%s,%s,'pending')""",
        (call_log["tenant_id"], event_key, external_id, json.dumps(payload, ensure_ascii=False)),
    )
    db.commit()
    return int(cursor.lastrowid or 0)


def _crm_signature(secret: str, timestamp: str, body: bytes) -> str:
    """CRM receiver contract: HMAC-SHA256 over "timestamp." + raw body bytes."""
    signed = timestamp.encode("utf-8") + b"." + body
    return hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()


def deliver_pending(db: Any, limit: int = 20, tenant_id: int | None = None, deadline: float | None = None) -> int:
    """Attempt pending events. Failures remain observable and retryable.

    Delivery is manual-trigger-only (no background worker calls this on a
    timer -- see app/main.py) -- an admin explicitly asks for a sync via
    POST /integrations/crm/sync. `tenant_id`, when given, scopes delivery
    to that tenant only, so one tenant's manual "sync now" click can never
    push another tenant's data as a side effect. `deadline` (a
    time.monotonic() value) stops before starting the next event once
    passed; anything not attempted stays pending, untouched.
    """
    cursor = db.cursor()
    if tenant_id is not None:
        cursor.execute(
            """SELECT * FROM crm_outbox_events WHERE status IN ('pending','failed')
               AND (next_attempt_at IS NULL OR next_attempt_at<=NOW()) AND tenant_id=%s
               ORDER BY id LIMIT %s""",
            (tenant_id, limit),
        )
    else:
        cursor.execute(
            """SELECT * FROM crm_outbox_events WHERE status IN ('pending','failed')
               AND (next_attempt_at IS NULL OR next_attempt_at<=NOW()) ORDER BY id LIMIT %s""",
            (limit,),
        )
    delivered = 0
    for event in cursor.fetchall():
        if deadline is not None and time.monotonic() >= deadline:
            break
        credentials = resolve_crm_credentials(db, int(event["tenant_id"]))
        endpoint = credentials["endpoint"]
        secret = credentials["signing_secret"]
        api_key = credentials.get("api_key") or ""
        if not endpoint or not secret or not api_key:
            # Pending is intentional: the CRM integration is not fully
            # configured for this tenant (endpoint + api_key + signing_secret
            # are all required by the CRM receiver).
            continue
        try:
            # Re-checked here, not just at save-time in set_credential: a
            # hostname's DNS record can change between when a tenant admin
            # saved it and this delivery attempt (DNS rebinding), and any
            # endpoint saved before this validation existed was never
            # checked at all. Never make the request without this passing.
            validate_safe_https_endpoint(endpoint)
        except UnsafeEndpointError as exc:
            cursor.execute(
                """UPDATE crm_outbox_events SET status='failed',attempt_count=attempt_count+1,
                   last_error=%s,next_attempt_at=DATE_ADD(NOW(), INTERVAL LEAST(60, POW(2,attempt_count)) MINUTE)
                   WHERE id=%s""",
                (f"UnsafeEndpointError: {str(exc)[:300]}", event["id"]),
            )
            continue
        body = event["payload_json"].encode("utf-8")
        timestamp = str(int(time.time()))
        headers = {
            "Content-Type": "application/json",
            "X-CRM-API-Key": api_key,
            "X-CRM-Timestamp": timestamp,
            "X-CRM-Signature": _crm_signature(secret, timestamp, body),
            "Idempotency-Key": event["event_key"],
            # Legacy gateway header retained for backwards compatibility;
            # the CRM receiver ignores it. It signs the same raw body.
            "X-DigiDARA-Signature": "sha256=" + hmac.new(
                secret.encode("utf-8"), body, hashlib.sha256
            ).hexdigest(),
        }
        try:
            response = requests.post(endpoint, data=body, headers=headers, timeout=10)
            response.raise_for_status()
            cursor.execute("UPDATE crm_outbox_events SET status='delivered', delivered_at=NOW(), last_error=NULL WHERE id=%s", (event["id"],))
            delivered += 1
        except Exception as exc:
            cursor.execute(
                """UPDATE crm_outbox_events SET status='failed',attempt_count=attempt_count+1,
                   last_error=%s,next_attempt_at=DATE_ADD(NOW(), INTERVAL LEAST(60, POW(2,attempt_count)) MINUTE)
                   WHERE id=%s""",
                (f"{type(exc).__name__}: {str(exc)[:300]}", event["id"]),
            )
    db.commit()
    return delivered


def count_waiting(db: Any, tenant_id: int) -> int:
    """Events not yet delivered for this tenant, including ones waiting out a retry delay."""
    cursor = db.cursor()
    cursor.execute(
        "SELECT COUNT(*) AS waiting FROM crm_outbox_events WHERE tenant_id=%s AND status IN ('pending','failed')",
        (tenant_id,),
    )
    return int((cursor.fetchone() or {}).get("waiting") or 0)


def sync_tenant(db: Any, tenant_id: int, time_budget: float = 8.0, batch_size: int = 20) -> dict[str, int]:
    """One "Sync Voice AI" click: deliver this tenant's queue in batches until
    it is empty, a batch makes no progress, or the time budget is spent (CRM
    waits for this response), then report what is still waiting."""
    deadline = time.monotonic() + time_budget
    delivered = 0
    while time.monotonic() < deadline:
        sent = deliver_pending(db, limit=batch_size, tenant_id=tenant_id, deadline=deadline)
        delivered += sent
        if sent == 0:
            break
    return {"delivered": delivered, "remaining": count_waiting(db, tenant_id)}
