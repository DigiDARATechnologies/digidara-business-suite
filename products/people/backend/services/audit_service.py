import json
import logging

logger = logging.getLogger(__name__)

from flask import g, has_request_context, request

from db import get_db_connection


SENSITIVE_KEYS = {
    "password", "password_hash", "token", "refresh_token", "secret",
    "otp", "bank_account", "pan", "aadhaar", "ssn", "cvv", "credit_card",
    "api_key", "secret_key", "jwt_secret", "authorization"
}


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
            try: resource.close()
            except Exception: logger.warning('database_cleanup_failed')


def write_audit(action, resource_type, resource_id=None, result="SUCCESS", old_values=None, new_values=None, metadata=None, connection=None):
    """Standalone calls are best-effort. Explicit connections join the caller transaction.

    No commit/rollback/connection-close is performed on a caller-owned transaction.
    """
    owns_connection = connection is None
    conn = connection
    cursor = None
    try:
        if conn is None:
            conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO audit_events
                (tenant_id, actor_id, action, resource_type, resource_id, result, ip_address, old_values, new_values, metadata)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            getattr(g, "tenant_id", None) if has_request_context() else None,
            getattr(g, "user_id", None) if has_request_context() else None,
            action, resource_type, str(resource_id) if resource_id is not None else None, result,
            request.remote_addr if has_request_context() else None,
            json.dumps(_safe(old_values)) if old_values is not None else None,
            json.dumps(_safe(new_values)) if new_values is not None else None,
            json.dumps(_safe(metadata)) if metadata is not None else None,
        ))
        if owns_connection:
            conn.commit()
        return True
    except Exception:
        if not owns_connection:
            # Explicit transaction participants must let the caller roll back.
            raise
        if conn is not None:
            try: conn.rollback()
            except Exception: logger.warning('audit_rollback_failed')
        logger.warning('audit_write_failed')
        return False
    finally:
        close_safely(cursor, conn if owns_connection else None)
