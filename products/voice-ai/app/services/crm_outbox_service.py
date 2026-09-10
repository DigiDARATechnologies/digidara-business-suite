"""Durable, idempotent delivery of completed Voice calls to the CRM gateway."""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import requests

from app.services.tenant_credentials_service import (
    UnsafeEndpointError,
    resolve_crm_credentials,
    validate_safe_https_endpoint,
)


def enqueue_completed_call(db: Any, call_log: dict) -> int:
    """Persist before delivery; duplicate finalization cannot create a second event."""
    cursor = db.cursor()
    event_key = f"voice.call.completed:{call_log['id']}"
    payload = {
        "event_id": event_key,
        "event_type": "voice.call.completed",
        "source_system": "voice_ai",
        "external_id": str(call_log["id"]),
        "tenant_id": call_log["tenant_id"],
        "call_reference": call_log.get("provider_call_id") or call_log.get("call_sid"),
        "customer_id": call_log["customer_id"],
        "summary": call_log.get("summary"),
        "qualification": call_log.get("qualification"),
        "lead_score": call_log.get("lead_score"),
        "outcome": call_log.get("outcome"),
        "followup_required": bool(call_log.get("followup_required")),
        "followup_date": str(call_log.get("followup_date") or "") or None,
    }
    cursor.execute(
        """INSERT IGNORE INTO crm_outbox_events
           (tenant_id,event_key,event_type,external_id,payload_json,status)
           VALUES (%s,%s,'voice.call.completed',%s,%s,'pending')""",
        (call_log["tenant_id"], event_key, str(call_log["id"]), json.dumps(payload, ensure_ascii=False)),
    )
    db.commit()
    return int(cursor.lastrowid or 0)


def deliver_pending(db: Any, limit: int = 20) -> int:
    """Attempt pending events. Failures remain observable and retryable."""
    cursor = db.cursor()
    cursor.execute(
        """SELECT * FROM crm_outbox_events WHERE status IN ('pending','failed')
           AND (next_attempt_at IS NULL OR next_attempt_at<=NOW()) ORDER BY id LIMIT %s""",
        (limit,),
    )
    delivered = 0
    for event in cursor.fetchall():
        credentials = resolve_crm_credentials(db, int(event["tenant_id"]))
        endpoint, secret = credentials["endpoint"], credentials["signing_secret"]
        if not endpoint or not secret:
            # Pending is intentional: no CRM is configured for this tenant.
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
        body = event["payload_json"]
        signature = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        try:
            response = requests.post(endpoint, data=body.encode(), headers={
                "Content-Type": "application/json", "X-DigiDARA-Signature": f"sha256={signature}",
                "Idempotency-Key": event["event_key"],
            }, timeout=10)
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
