import json

from flask import g, has_request_context, request

from db import get_db_connection


SENSITIVE_KEYS = {"password", "password_hash", "token", "refresh_token", "secret", "otp", "bank_account"}


def _safe(value):
    if not isinstance(value, dict):
        return value
    return {key: "[REDACTED]" if key.lower() in SENSITIVE_KEYS else item for key, item in value.items()}


def write_audit(action, resource_type, resource_id=None, result="SUCCESS", old_values=None, new_values=None, metadata=None, connection=None):
    """Best-effort audit writer. Employee/document transactions must not fail solely from telemetry loss."""
    owns_connection = connection is None
    conn = connection or get_db_connection()
    cursor = conn.cursor()
    try:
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
    except Exception as error:
        if owns_connection:
            conn.rollback()
        print(f"AUDIT_WRITE_FAILED action={action} resource_type={resource_type}: {error}")
    finally:
        cursor.close()
        if owns_connection:
            conn.close()
