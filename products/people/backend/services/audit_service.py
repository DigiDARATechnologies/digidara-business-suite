import hashlib
import json
import logging
import os
import threading
import time
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

from flask import g, has_request_context, request

from db import get_db_connection


SENSITIVE_KEYS = {
    "password", "password_hash", "token", "refresh_token", "secret",
    "otp", "bank_account", "pan", "aadhaar", "ssn", "cvv", "credit_card",
    "api_key", "secret_key", "jwt_secret", "authorization"
}

_ANOMALY_LOCK = threading.Lock()
_ANOMALY_BUCKETS: dict[str, list[float]] = {}


def _safe(value):
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if any(s in key.lower() for s in SENSITIVE_KEYS) else _safe(item)
            for key, item in value.items()
        }
    elif isinstance(value, list):
        return [_safe(item) for item in value]
    return value


def close_safely(*resources):
    """Cleanup must not replace a committed business outcome."""
    for resource in resources:
        if resource is not None:
            try:
                resource.close()
            except Exception:
                logger.warning('database_cleanup_failed')


def compute_audit_entry_hash(prev_hash: str, tenant_id, actor_id, action: str, resource_type: str, resource_id, result: str) -> str:
    payload = f"{prev_hash}|{tenant_id or ''}|{actor_id or ''}|{action}|{resource_type}|{resource_id or ''}|{result}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_audit_chain(cursor, tenant_id=None) -> Tuple[bool, int, Optional[int]]:
    """Verify hash-chained audit_events integrity. Returns (is_valid, checked_count, broken_id)."""
    if tenant_id is not None:
        cursor.execute(
            "SELECT id, tenant_id, actor_id, action, resource_type, resource_id, result, prev_hash, entry_hash "
            "FROM audit_events WHERE tenant_id=%s AND entry_hash IS NOT NULL ORDER BY id ASC",
            (tenant_id,),
        )
    else:
        cursor.execute(
            "SELECT id, tenant_id, actor_id, action, resource_type, resource_id, result, prev_hash, entry_hash "
            "FROM audit_events WHERE entry_hash IS NOT NULL ORDER BY id ASC"
        )
    rows = cursor.fetchall() or []
    expected_prev = "0" * 64
    checked = 0
    for row in rows:
        r = row if isinstance(row, dict) else {
            "id": row[0], "tenant_id": row[1], "actor_id": row[2], "action": row[3],
            "resource_type": row[4], "resource_id": row[5], "result": row[6],
            "prev_hash": row[7], "entry_hash": row[8],
        }
        if r.get("prev_hash") != expected_prev:
            return False, checked, r["id"]
        expected_entry = compute_audit_entry_hash(
            expected_prev, r.get("tenant_id"), r.get("actor_id"),
            r.get("action"), r.get("resource_type"), r.get("resource_id"), r.get("result")
        )
        if r.get("entry_hash") != expected_entry:
            return False, checked, r["id"]
        expected_prev = expected_entry
        checked += 1
    return True, checked, None


def dispatch_security_alert(event_type: str, details: dict) -> None:
    """Best-effort webhook alert for anomaly detection (F-19)."""
    webhook = os.environ.get("PEOPLE_ALERT_WEBHOOK", "").strip()
    if not webhook:
        return
    try:
        from services.network_security import safe_fetch
        safe_fetch(
            webhook,
            method="POST",
            timeout=3.0,
            json={"event": event_type, "details": _safe(details)},
        )
    except Exception:
        logger.warning("security_alert_dispatch_failed event=%s", event_type)


def record_security_anomaly(event_type: str, actor_key: str, threshold: int = 10, window_seconds: int = 300, details: Optional[dict] = None) -> bool:
    """Track sliding-window security events and emit webhook alert when threshold is exceeded."""
    now = time.time()
    bucket_key = f"{event_type}:{actor_key}"
    triggered = False
    with _ANOMALY_LOCK:
        stamps = [ts for ts in _ANOMALY_BUCKETS.get(bucket_key, []) if now - ts <= window_seconds]
        stamps.append(now)
        _ANOMALY_BUCKETS[bucket_key] = stamps
        if len(stamps) == threshold:
            triggered = True
    if triggered:
        logger.warning("security_anomaly_detected type=%s actor=%s count=%s", event_type, actor_key, threshold)
        dispatch_security_alert(event_type, {"actor": actor_key, "count": threshold, **(details or {})})
    return triggered


def write_audit(action, resource_type, resource_id=None, result="SUCCESS", old_values=None, new_values=None, metadata=None, connection=None):
    """Standalone calls are best-effort. Explicit connections join the caller transaction."""
    owns_connection = connection is None
    conn = connection
    cursor = None
    try:
        if conn is None:
            conn = get_db_connection()
        cursor = conn.cursor()
        tenant_id = getattr(g, "tenant_id", None) if has_request_context() else None
        actor_id = getattr(g, "user_id", None) if has_request_context() else None
        res_id_str = str(resource_id) if resource_id is not None else None
        ip_addr = request.remote_addr if has_request_context() else None

        prev_hash = "0" * 64
        try:
            if tenant_id is not None:
                cursor.execute(
                    "SELECT entry_hash FROM audit_events WHERE tenant_id=%s AND entry_hash IS NOT NULL ORDER BY id DESC LIMIT 1",
                    (tenant_id,),
                )
            else:
                cursor.execute(
                    "SELECT entry_hash FROM audit_events WHERE entry_hash IS NOT NULL ORDER BY id DESC LIMIT 1"
                )
            last_row = cursor.fetchone()
            if last_row:
                last_val = last_row["entry_hash"] if isinstance(last_row, dict) else last_row[0]
                if last_val:
                    prev_hash = last_val
            entry_hash = compute_audit_entry_hash(prev_hash, tenant_id, actor_id, action, resource_type, res_id_str, result)
            cursor.execute("""
                INSERT INTO audit_events
                    (tenant_id, actor_id, action, resource_type, resource_id, result, ip_address, old_values, new_values, metadata, prev_hash, entry_hash)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                tenant_id, actor_id, action, resource_type, res_id_str, result, ip_addr,
                json.dumps(_safe(old_values)) if old_values is not None else None,
                json.dumps(_safe(new_values)) if new_values is not None else None,
                json.dumps(_safe(metadata)) if metadata is not None else None,
                prev_hash, entry_hash,
            ))
        except Exception:
            # Backward compatibility for pre-033 schemas / mocked cursors
            cursor.execute("""
                INSERT INTO audit_events
                    (tenant_id, actor_id, action, resource_type, resource_id, result, ip_address, old_values, new_values, metadata)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                tenant_id, actor_id, action, resource_type, res_id_str, result, ip_addr,
                json.dumps(_safe(old_values)) if old_values is not None else None,
                json.dumps(_safe(new_values)) if new_values is not None else None,
                json.dumps(_safe(metadata)) if metadata is not None else None,
            ))
        if owns_connection:
            conn.commit()
        return True
    except Exception:
        if not owns_connection:
            raise
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                logger.warning('audit_rollback_failed')
        logger.warning('audit_write_failed')
        return False
    finally:
        close_safely(cursor, conn if owns_connection else None)
