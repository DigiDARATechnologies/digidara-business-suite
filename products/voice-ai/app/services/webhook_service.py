"""Outgoing lead webhook: send Voice AI leads to any HTTPS endpoint.

Lets a workspace whose CRM is not DigiDARA CRM (Zoho, HubSpot, ... usually via
Zapier / Make / n8n) receive its Voice AI leads. Independent of the DigiDARA
CRM link: delivery is tracked per outbox event in `webhook_deliveries`, so
sending a lead to the webhook never marks it synced to DigiDARA CRM, and the
reverse.

Two ways leads are sent:
  * automatic (per-workspace switch): right after each completed call, plus a
    retry loop for failures (app/main.py);
  * "Send now" from Settings, with the same hot/warm/cold/unrated/not-called
    choice as CRM's sync panel.

Every request is signed so receivers can verify it came from Voice AI:
    X-DigiDARA-Timestamp: <unix seconds>
    X-DigiDARA-Signature: sha256=<hex HMAC-SHA256(secret, "{timestamp}.{raw_body}")>
    X-DigiDARA-Event:     lead.call_completed | lead.added | webhook.test
    Idempotency-Key:      the event id (stable across retries)
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
import uuid
from urllib.parse import urlsplit
from datetime import datetime
from typing import Any

import requests

from app.services.delivery_acceptance import acceptance

from app.services import crm_outbox_service as outbox
from app.services.tenant_credentials_service import (
    UnsafeEndpointError,
    delete_credential,
    get_credential,
    set_credential,
    validate_safe_https_endpoint,
)

PROVIDER = "webhook"
REQUEST_TIMEOUT = 10
MAX_ATTEMPTS = 8  # 1, 2, 4, 8, 16, 32, 60, 60 minutes apart, then give up
PUBLIC_EVENTS = {"voice.call.completed": "lead.call_completed", outbox.CONTACT_EVENT: "lead.added"}


class WebhookError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


# --------------------------------------------------------------------------- settings

def get_settings(db: Any, tenant_id: int) -> dict | None:
    stored = get_credential(db, tenant_id, PROVIDER)
    if not stored or not stored.get("url") or not stored.get("secret"):
        return None
    return {"url": stored["url"], "secret": stored["secret"], "auto_send": stored.get("auto_send") == "1"}


def public_settings(db: Any, tenant_id: int) -> dict:
    settings = get_settings(db, tenant_id)
    if not settings:
        return {"configured": False}
    return {
        "configured": True,
        "url": settings["url"],
        "auto_send": settings["auto_send"],
        "secret_hint": "…" + settings["secret"][-4:],
    }


def _validate_url(url: str) -> str:
    url = (url or "").strip()
    try:
        validate_safe_https_endpoint(url)
    except UnsafeEndpointError as exc:
        raise WebhookError(str(exc).replace("CRM endpoint", "Webhook URL")) from exc
    return url


def save_settings(db: Any, tenant_id: int, url: str, auto_send: bool) -> dict:
    """Create or update. A new secret is generated only on first save and is
    returned in full once, so the receiver can be configured with it."""
    url = _validate_url(url)
    existing = get_settings(db, tenant_id)
    secret = existing["secret"] if existing else "whsec_" + secrets.token_urlsafe(32)
    set_credential(db, tenant_id, PROVIDER, {"url": url, "secret": secret, "auto_send": "1" if auto_send else "0"})
    result = public_settings(db, tenant_id)
    if not existing:
        result["secret"] = secret
    return result


def rotate_secret(db: Any, tenant_id: int) -> dict:
    settings = get_settings(db, tenant_id)
    if not settings:
        raise WebhookError("Add a webhook URL first.", 404)
    secret = "whsec_" + secrets.token_urlsafe(32)
    set_credential(db, tenant_id, PROVIDER, {
        "url": settings["url"], "secret": secret, "auto_send": "1" if settings["auto_send"] else "0",
    })
    return {**public_settings(db, tenant_id), "secret": secret}


def remove_settings(db: Any, tenant_id: int) -> None:
    delete_credential(db, tenant_id, PROVIDER)


# --------------------------------------------------------------------------- payload + transport

def _public_payload(event: dict) -> dict:
    """Stable, documented webhook body built from the stored outbox payload."""
    data = json.loads(event["payload_json"])
    tier = event.get("tier")
    if tier is None:
        tier = data.get("qualification")
    temperature = tier if tier in outbox.LABELLED_TIERS else ("not_called" if tier == outbox.NOT_CALLED else "unrated")
    return {
        "event": PUBLIC_EVENTS.get(event["event_type"], event["event_type"]),
        "event_id": event["event_key"],
        "workspace_id": event["tenant_id"],
        "sent_at": datetime.utcnow().isoformat() + "Z",
        "lead": {
            "name": data.get("name"),
            "phone": data.get("phone"),
            "email": data.get("email"),
            "temperature": temperature,
            "score": data.get("lead_score"),
            "interest": data.get("course_name") or data.get("service"),
            "category": data.get("lead_category"),
            "summary": data.get("summary") or data.get("qualification_summary"),
            "outcome": data.get("outcome"),
            "followup_required": data.get("followup_required"),
            "followup_date": data.get("followup_date"),
            "occurred_at": data.get("external_created_at"),
            "source": "voice_ai",
        },
    }


def _sign(secret: str, timestamp: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), timestamp.encode("utf-8") + b"." + body, hashlib.sha256).hexdigest()


def public_delivery_error(error: str | None, status: int | None = None) -> str | None:
    """Old records may include bearer URLs or untrusted response bodies."""
    if not error:
        return None
    if error.startswith(("skipped: ", "failed: ")) and "http" not in error.lower():
        return error[:220]
    return f"HTTP {status}; delivery failed" if status else "Delivery failed; details redacted"


def _post(settings: dict, body_obj: dict) -> tuple[bool, int | None, str | None]:
    """One signed POST. Returns (ok, http_status, error). Never follows
    redirects (a redirect could point at an internal address)."""
    try:
        _validate_url(settings["url"])  # re-checked every time: DNS can change
    except WebhookError as exc:
        return False, None, str(exc)
    body = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")
    timestamp = str(int(time.time()))
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "DigiDARA-VoiceAI-Webhook/1",
        "X-DigiDARA-Event": body_obj["event"],
        "X-DigiDARA-Timestamp": timestamp,
        "X-DigiDARA-Signature": _sign(settings["secret"], timestamp, body),
        "Idempotency-Key": body_obj["event_id"],
    }
    try:
        response = requests.post(settings["url"], data=body, headers=headers, timeout=REQUEST_TIMEOUT, allow_redirects=False)
    except requests.RequestException as exc:
        return False, None, f"Transport error: {type(exc).__name__}"
    if not urlsplit(settings["url"]).path.startswith("/api/integrations/inbound/"):
        if 200 <= response.status_code < 300:
            return True, response.status_code, None
        return False, response.status_code, f"HTTP {response.status_code}; response body redacted"
    status, reason, _result = acceptance(response, body_obj["event_id"])
    if status == "accepted":
        return True, response.status_code, None
    return False, response.status_code, f"{status}: {reason}"


def send_test(db: Any, tenant_id: int) -> dict:
    settings = get_settings(db, tenant_id)
    if not settings:
        raise WebhookError("Add a webhook URL first.", 404)
    sample = {
        "event": "webhook.test",
        "event_id": f"webhook.test:{tenant_id}:{int(time.time())}",
        "workspace_id": tenant_id,
        "sent_at": datetime.utcnow().isoformat() + "Z",
        "lead": {
            "name": "Test Lead", "phone": "+910000000000", "email": "test@example.com", "temperature": "warm",
            "score": 60, "interest": "Sample course", "category": "course",
            "summary": "This is a test event from DigiDARA Voice AI.", "outcome": "test",
            "followup_required": False, "followup_date": None, "occurred_at": None, "source": "voice_ai",
        },
    }
    ok, status, error = _post(settings, sample)
    _log(db, tenant_id, None, "delivered" if ok else "failed", status, error, test=True)
    return {"ok": ok, "status_code": status, "error": error}


# --------------------------------------------------------------------------- delivery tracking

def _log(db: Any, tenant_id: int, event_id: int | None, status: str, http_status: int | None,
         error: str | None, test: bool = False, claim: str | None = None) -> bool:
    cursor = db.cursor()
    if claim is not None:
        if status == "delivered":
            cursor.execute("""UPDATE webhook_deliveries SET status='delivered',attempt_count=attempt_count+1,
                response_code=%s,last_error=NULL,next_attempt_at=NULL,delivered_at=NOW(),claim_token=NULL,claim_until=NULL
                WHERE tenant_id=%s AND outbox_event_id=%s AND claim_token=%s""", (http_status, tenant_id, event_id, claim))
        else:
            cursor.execute("""UPDATE webhook_deliveries SET status=IF(attempt_count+1 >= %s,'gave_up','failed'),
                attempt_count=attempt_count+1,response_code=%s,last_error=%s,
                next_attempt_at=DATE_ADD(NOW(), INTERVAL LEAST(60, POW(2,attempt_count)) MINUTE),claim_token=NULL,claim_until=NULL
                WHERE tenant_id=%s AND outbox_event_id=%s AND claim_token=%s""", (MAX_ATTEMPTS, http_status, error, tenant_id, event_id, claim))
        recorded = cursor.rowcount == 1
        db.commit()
        return recorded
    if event_id is None:
        cursor.execute(
            """INSERT INTO webhook_deliveries (tenant_id, outbox_event_id, is_test, status, attempt_count,
               response_code, last_error, delivered_at) VALUES (%s, NULL, %s, %s, 1, %s, %s, %s)""",
            (tenant_id, 1 if test else 0, status, http_status, error, datetime.utcnow() if status == "delivered" else None),
        )
    elif status == "delivered":
        cursor.execute(
            """INSERT INTO webhook_deliveries (tenant_id, outbox_event_id, status, attempt_count, response_code, delivered_at)
               VALUES (%s, %s, 'delivered', 1, %s, NOW())
               ON DUPLICATE KEY UPDATE status='delivered', attempt_count=attempt_count+1, response_code=VALUES(response_code),
               last_error=NULL, next_attempt_at=NULL, delivered_at=NOW()""",
            (tenant_id, event_id, http_status),
        )
    else:
        cursor.execute(
            """INSERT INTO webhook_deliveries (tenant_id, outbox_event_id, status, attempt_count, response_code, last_error, next_attempt_at)
               VALUES (%s, %s, 'failed', 1, %s, %s, DATE_ADD(NOW(), INTERVAL 1 MINUTE))
               ON DUPLICATE KEY UPDATE status=IF(attempt_count+1 >= %s, 'gave_up', 'failed'), attempt_count=attempt_count+1,
               response_code=VALUES(response_code), last_error=VALUES(last_error),
               next_attempt_at=DATE_ADD(NOW(), INTERVAL LEAST(60, POW(2, attempt_count)) MINUTE)""",
            (tenant_id, event_id, http_status, error, MAX_ATTEMPTS),
        )
    db.commit()
    return True


# Outbox events not yet delivered to the webhook (and not given up / waiting a retry delay).
_UNSENT_SQL = f"""FROM crm_outbox_events e
    JOIN api_credentials a ON a.tenant_id=e.tenant_id AND a.provider='webhook' AND e.created_at>a.created_at
    LEFT JOIN call_logs c ON {outbox.CALL_JOIN_SQL}
    LEFT JOIN webhook_deliveries w ON w.outbox_event_id=e.id
    WHERE e.tenant_id=%s AND (w.claim_token IS NULL OR w.claim_until<=NOW()) AND (w.id IS NULL OR (w.status IN ('queued','failed') AND (w.next_attempt_at IS NULL OR w.next_attempt_at<=NOW())))"""


def _claim_delivery(db: Any, tenant_id: int, event_id: int) -> str | None:
    cursor = db.cursor()
    cursor.execute("""INSERT IGNORE INTO webhook_deliveries (tenant_id,outbox_event_id,status,attempt_count)
                      VALUES (%s,%s,'queued',0)""", (tenant_id, event_id))
    token = uuid.uuid4().hex
    cursor.execute("""UPDATE webhook_deliveries SET claim_token=%s,claim_until=DATE_ADD(NOW(), INTERVAL 5 MINUTE)
                      WHERE tenant_id=%s AND outbox_event_id=%s AND status IN ('queued','failed')
                      AND (next_attempt_at IS NULL OR next_attempt_at<=NOW())
                      AND (claim_token IS NULL OR claim_until<=NOW())""", (token, tenant_id, event_id))
    claimed = cursor.rowcount == 1
    db.commit()
    return token if claimed else None


def _deliver(db: Any, tenant_id: int, settings: dict, extra_sql: str, params: tuple, deadline: float, limit: int = 50) -> int:
    cursor = db.cursor()
    cursor.execute(
        f"SELECT e.*, {outbox.TIER_SQL} AS tier {_UNSENT_SQL}{extra_sql} ORDER BY e.id LIMIT %s",
        (tenant_id, *params, limit),
    )
    sent = 0
    for event in cursor.fetchall():
        if time.monotonic() >= deadline:
            break
        claim = _claim_delivery(db, tenant_id, event["id"])
        if not claim:
            continue
        ok, status, error = _post(settings, _public_payload(event))
        recorded = _log(db, tenant_id, event["id"], "delivered" if ok else "failed", status, error, claim=claim)
        sent += 1 if ok and recorded else 0
    return sent


def waiting_by_tier(db: Any, tenant_id: int) -> dict[str, int]:
    """Leads not yet sent to the webhook, per Voice AI label (same tiers as CRM sync)."""
    settings = get_settings(db, tenant_id)
    if not settings:
        return {**{tier: 0 for tier in outbox.ALL_TIERS}, "total": 0}
    cursor = db.cursor()
    cursor.execute(f"SELECT {outbox.TIER_SQL} AS tier, COUNT(*) AS waiting {_UNSENT_SQL} GROUP BY tier", (tenant_id,))
    counts = {tier: 0 for tier in outbox.ALL_TIERS}
    for row in cursor.fetchall():
        counts[row["tier"]] = int(row["waiting"] or 0)
    cursor.execute(f"SELECT COUNT(*) AS waiting {outbox.UNCALLED_CUSTOMERS_SQL}", (tenant_id,))
    counts[outbox.NOT_CALLED] += int((cursor.fetchone() or {}).get("waiting") or 0)
    counts["total"] = sum(counts[tier] for tier in outbox.ALL_TIERS)
    return counts


def send_now(db: Any, tenant_id: int, tiers: list[str], time_budget: float = 20.0) -> dict:
    settings = get_settings(db, tenant_id)
    if not settings:
        raise WebhookError("Add a webhook URL first.", 404)
    if outbox.NOT_CALLED in tiers:
        outbox.enqueue_uncalled_customers(db, tenant_id)
    tier_filter, tier_params = outbox._tier_filter(tiers)
    deadline = time.monotonic() + time_budget
    sent = 0
    while time.monotonic() < deadline:
        batch = _deliver(db, tenant_id, settings, tier_filter, tier_params, deadline)
        sent += batch
        if batch == 0:
            break
    remaining = waiting_by_tier(db, tenant_id)
    return {"delivered": sent, "remaining": sum(remaining[tier] for tier in tiers if tier in remaining)}


def send_event_now(db: Any, tenant_id: int, event_key: str) -> bool:
    """Automatic mode: deliver one freshly enqueued call right away."""
    settings = get_settings(db, tenant_id)
    if not settings or not settings["auto_send"]:
        return False
    return _deliver(db, tenant_id, settings, " AND e.event_key=%s", (event_key,), time.monotonic() + REQUEST_TIMEOUT + 5, limit=1) > 0


def retry_due(db: Any, max_tenants: int = 50) -> int:
    """Recover unattempted events and due failures for auto-send workspaces."""
    if max_tenants <= 0:
        return 0
    cursor = db.cursor()
    cursor.execute(
        """SELECT DISTINCT e.tenant_id FROM crm_outbox_events e
           JOIN api_credentials a ON a.tenant_id=e.tenant_id AND a.provider='webhook' AND e.created_at>a.created_at
           LEFT JOIN webhook_deliveries w ON w.outbox_event_id=e.id
           WHERE (w.id IS NULL OR (w.status IN ('queued','failed') AND (w.next_attempt_at IS NULL OR w.next_attempt_at<=NOW())))
           AND (w.claim_token IS NULL OR w.claim_until<=NOW()) ORDER BY e.tenant_id""",
        (),
    )
    sent = 0
    enabled_tenants = 0
    for row in cursor.fetchall():
        tenant_id = int(row["tenant_id"])
        settings = get_settings(db, tenant_id)
        if settings and settings["auto_send"]:
            enabled_tenants += 1
            sent += _deliver(db, tenant_id, settings, "", (), time.monotonic() + 20)
            if enabled_tenants >= max_tenants:
                break
    return sent


def recent_deliveries(db: Any, tenant_id: int, limit: int = 20) -> list[dict]:
    cursor = db.cursor()
    cursor.execute(
        """SELECT w.id, w.is_test, w.status, w.attempt_count, w.response_code, w.last_error,
                  w.delivered_at, w.next_attempt_at, w.updated_at, e.event_type, e.payload_json
           FROM webhook_deliveries w LEFT JOIN crm_outbox_events e ON e.id=w.outbox_event_id
           WHERE w.tenant_id=%s ORDER BY w.updated_at DESC, w.id DESC LIMIT %s""",
        (tenant_id, limit),
    )
    items = []
    for row in cursor.fetchall():
        name = None
        if row.get("payload_json"):
            try:
                name = json.loads(row["payload_json"]).get("name")
            except ValueError:
                name = None
        items.append({
            "id": row["id"],
            "event": "webhook.test" if row["is_test"] else PUBLIC_EVENTS.get(row.get("event_type"), row.get("event_type")),
            "lead_name": "Test Lead" if row["is_test"] else name,
            "status": row["status"],
            "attempts": row["attempt_count"],
            "response_code": row["response_code"],
            "error": public_delivery_error(row["last_error"], row["response_code"]),
            "at": (row.get("updated_at") or row.get("delivered_at")).isoformat() if (row.get("updated_at") or row.get("delivered_at")) else None,
            "next_attempt_at": row["next_attempt_at"].isoformat() if row.get("next_attempt_at") else None,
        })
    return items
