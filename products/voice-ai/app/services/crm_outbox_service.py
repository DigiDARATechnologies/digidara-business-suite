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

# Voice AI's own per-call label (call_logs.qualification). Anything other than
# hot/warm/cold -- the 'unqualified' default, NULL, a call log that no longer
# exists -- is "unrated", never guessed from the score.
LABELLED_TIERS = ("hot", "warm", "cold")
CALL_TIERS = (*LABELLED_TIERS, "unrated")
# "not_called": a Voice AI customer with no completed call yet (e.g. a Bulk
# Calling row still in the queue), sent to CRM only when explicitly chosen,
# as a contact-only lead. A later call updates that same CRM lead by phone.
NOT_CALLED = "not_called"
ALL_TIERS = (*CALL_TIERS, NOT_CALLED)
CONTACT_EVENT = "voice.customer.added"
# Call events' event_key is "voice.call.completed:<call_log id>".
CALL_JOIN_SQL = (
    "e.event_type='voice.call.completed' AND c.tenant_id=e.tenant_id "
    "AND c.id=CAST(SUBSTRING_INDEX(e.event_key, ':', -1) AS UNSIGNED)"
)
TIER_SQL = (
    f"CASE WHEN e.event_type='{CONTACT_EVENT}' THEN '{NOT_CALLED}' "
    "WHEN c.qualification IN ('hot','warm','cold') THEN c.qualification ELSE 'unrated' END"
)
# Customers never called (no completed call) who have not been sent as a contact.
UNCALLED_CUSTOMERS_SQL = f"""FROM customers cu
    WHERE cu.tenant_id=%s AND COALESCE(cu.do_not_call,0)=0 AND COALESCE(cu.phone,'')<>''
      AND NOT EXISTS (SELECT 1 FROM call_logs l WHERE l.tenant_id=cu.tenant_id
                      AND l.customer_id=cu.id AND l.status='completed')
      AND NOT EXISTS (SELECT 1 FROM crm_outbox_events x WHERE x.tenant_id=cu.tenant_id
                      AND x.event_key=CONCAT('{CONTACT_EVENT}:', cu.id))"""


def _tier_filter(tiers: list[str] | None) -> tuple[str, tuple[str, ...]]:
    """SQL + params limiting events to the chosen labels; no filter when None."""
    if tiers is None:
        return "", ()
    chosen = tuple(tier for tier in ALL_TIERS if tier in set(tiers))
    if not chosen:
        return " AND 1=0", ()
    return f" AND {TIER_SQL} IN ({','.join(['%s'] * len(chosen))})", chosen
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


def deliver_pending(
    db: Any,
    limit: int = 20,
    tenant_id: int | None = None,
    deadline: float | None = None,
    tiers: list[str] | None = None,
) -> int:
    """Attempt pending events. Failures remain observable and retryable.

    Delivery is manual-trigger-only (no background worker calls this on a
    timer -- see app/main.py) -- an admin explicitly asks for a sync via
    POST /integrations/crm/sync. `tenant_id`, when given, scopes delivery
    to that tenant only, so one tenant's manual "sync now" click can never
    push another tenant's data as a side effect. `deadline` (a
    time.monotonic() value) stops before starting the next event once
    passed; anything not attempted stays pending, untouched. `tiers`
    (with tenant_id) limits delivery to calls whose Voice AI label is in
    that list -- hot/warm/cold, or "unrated" for anything else; the rest
    stay pending for a later sync.
    """
    cursor = db.cursor()
    if tenant_id is not None:
        tier_filter, tier_params = _tier_filter(tiers)
        cursor.execute(
            f"""SELECT e.*, {TIER_SQL} AS tier FROM crm_outbox_events e
               LEFT JOIN call_logs c ON {CALL_JOIN_SQL}
               WHERE e.status IN ('pending','failed')
               AND (e.next_attempt_at IS NULL OR e.next_attempt_at<=NOW()) AND e.tenant_id=%s{tier_filter}
               ORDER BY e.id LIMIT %s""",
            (tenant_id, *tier_params, limit),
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
        if event.get("tier"):
            # Attach the call's current Voice AI label so CRM can use it as the
            # lead temperature; persisted so the signed body is the stored body.
            payload = json.loads(event["payload_json"])
            payload["qualification"] = event["tier"] if event["tier"] in LABELLED_TIERS else None
            event["payload_json"] = json.dumps(payload, ensure_ascii=False)
            cursor.execute("UPDATE crm_outbox_events SET payload_json=%s WHERE id=%s", (event["payload_json"], event["id"]))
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
            response = requests.post(endpoint, data=body, headers=headers, timeout=10, allow_redirects=False)
            if not 200 <= response.status_code < 300:
                raise requests.HTTPError(f"HTTP {response.status_code}")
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


def count_waiting(db: Any, tenant_id: int, tiers: list[str] | None = None) -> int:
    """Events not yet delivered for this tenant, including ones waiting out a retry delay."""
    tier_filter, tier_params = _tier_filter(tiers)
    cursor = db.cursor()
    cursor.execute(
        f"""SELECT COUNT(*) AS waiting FROM crm_outbox_events e LEFT JOIN call_logs c ON {CALL_JOIN_SQL}
            WHERE e.tenant_id=%s AND e.status IN ('pending','failed'){tier_filter}""",
        (tenant_id, *tier_params),
    )
    return int((cursor.fetchone() or {}).get("waiting") or 0)


def waiting_by_tier(db: Any, tenant_id: int) -> dict[str, int]:
    """What a "Sync Voice AI" click could send, per Voice AI label."""
    cursor = db.cursor()
    cursor.execute(
        f"""SELECT {TIER_SQL} AS tier, COUNT(*) AS waiting FROM crm_outbox_events e
            LEFT JOIN call_logs c ON {CALL_JOIN_SQL}
            WHERE e.tenant_id=%s AND e.status IN ('pending','failed') GROUP BY tier""",
        (tenant_id,),
    )
    counts = {tier: 0 for tier in ALL_TIERS}
    for row in cursor.fetchall():
        counts[row["tier"]] = int(row["waiting"] or 0)
    cursor.execute(f"SELECT COUNT(*) AS waiting {UNCALLED_CUSTOMERS_SQL}", (tenant_id,))
    counts[NOT_CALLED] += int((cursor.fetchone() or {}).get("waiting") or 0)
    counts["total"] = sum(counts[tier] for tier in ALL_TIERS)
    return counts


def enqueue_uncalled_customers(db: Any, tenant_id: int) -> int:
    """Queue every never-called customer once as a contact-only CRM lead."""
    cursor = db.cursor()
    cursor.execute(f"SELECT cu.id, cu.name, cu.phone, cu.email, cu.created_at {UNCALLED_CUSTOMERS_SQL}", (tenant_id,))
    queued = 0
    for customer in cursor.fetchall():
        event_key = f"{CONTACT_EVENT}:{customer['id']}"
        payload = {
            "event_id": event_key,
            "event_type": CONTACT_EVENT,
            "source_system": SOURCE_SYSTEM,
            "source": CRM_SOURCE,
            "external_id": f"voice-ai:customer:{customer['id']}",
            "external_created_at": _iso_utc(customer.get("created_at")),
            "tenant_id": tenant_id,
            "name": customer["name"],
            "phone": customer["phone"],
            "email": customer.get("email") or None,
            "service": "Voice Call",
            "lead_category": "course",
            "qualification": None,
            "summary": "Added in Voice AI; not called yet.",
        }
        cursor.execute(
            """INSERT IGNORE INTO crm_outbox_events
               (tenant_id,event_key,event_type,external_id,payload_json,status)
               VALUES (%s,%s,%s,%s,%s,'pending')""",
            (tenant_id, event_key, CONTACT_EVENT, payload["external_id"], json.dumps(payload, ensure_ascii=False)),
        )
        queued += int(cursor.rowcount or 0)
    db.commit()
    return queued


def sync_tenant(
    db: Any, tenant_id: int, time_budget: float = 8.0, batch_size: int = 20, tiers: list[str] | None = None,
) -> dict[str, int]:
    """One "Sync Voice AI" click: deliver this tenant's queue in batches until
    it is empty, a batch makes no progress, or the time budget is spent (CRM
    waits for this response), then report what is still waiting."""
    deadline = time.monotonic() + time_budget
    if tiers is not None and NOT_CALLED in tiers:
        enqueue_uncalled_customers(db, tenant_id)
    delivered = 0
    while time.monotonic() < deadline:
        sent = deliver_pending(db, limit=batch_size, tenant_id=tenant_id, deadline=deadline, tiers=tiers)
        delivered += sent
        if sent == 0:
            break
    remaining = count_waiting(db, tenant_id, tiers)
    if tiers is not None and NOT_CALLED in tiers:
        cursor = db.cursor()
        cursor.execute(f"SELECT COUNT(*) AS waiting {UNCALLED_CUSTOMERS_SQL}", (tenant_id,))
        remaining += int((cursor.fetchone() or {}).get("waiting") or 0)
    return {"delivered": delivered, "remaining": remaining}
