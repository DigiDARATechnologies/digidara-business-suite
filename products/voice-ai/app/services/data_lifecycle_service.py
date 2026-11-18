"""Tenant-scoped data export and expired call-content retention operations."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any


# Deliberately omit password hashes, encrypted provider credentials, OAuth
# tokens, raw payment/provider webhook payloads, and internal session secrets.
_TENANT_TABLES = (
    "customers", "campaigns", "call_logs", "realtime_usage",
    "shared_service_usage", "audit_logs", "suppression_list",
    "bulk_upload_rows", "knowledge_chunks", "tenant_synonyms", "tenant_branches",
    "customer_field_definitions", "appointments", "campaign_qa_pairs",
)


def export_tenant_data(db: Any, tenant_id: int) -> bytes:
    """Build a ZIP containing JSON datasets belonging only to ``tenant_id``."""
    if not isinstance(tenant_id, int) or tenant_id < 1:
        raise ValueError("A valid tenant_id is required")
    cursor = db.cursor()
    cursor.execute("SELECT id,name,slug,plan_code,data_retention_days,created_at FROM tenants WHERE id=%s", (tenant_id,))
    tenant = cursor.fetchone()
    if not tenant:
        raise LookupError("Tenant not found")

    datasets: dict[str, Any] = {"tenant": tenant}
    cursor.execute(
        "SELECT id,email,full_name,role_code,is_active,created_at,last_login_at "
        "FROM app_users WHERE tenant_id=%s AND role_code<>'platform_admin' ORDER BY id", (tenant_id,),
    )
    datasets["users"] = cursor.fetchall()
    for table in _TENANT_TABLES:
        cursor.execute(f"SELECT * FROM `{table}` WHERE tenant_id=%s ORDER BY id", (tenant_id,))
        datasets[table] = cursor.fetchall()

    # conversations and follow-up records inherit scope through the owning
    # customer's tenant; these tables intentionally have no tenant_id column.
    cursor.execute(
        """SELECT cv.* FROM conversations cv
           JOIN customers c ON c.id=cv.customer_id
           WHERE c.tenant_id=%s ORDER BY cv.id""", (tenant_id,),
    )
    datasets["conversations"] = cursor.fetchall()
    cursor.execute(
        """SELECT f.* FROM followup_reminders f
           JOIN customers c ON c.id=f.customer_id
           WHERE c.tenant_id=%s ORDER BY f.id""", (tenant_id,),
    )
    datasets["followup_reminders"] = cursor.fetchall()
    cursor.execute(
        """SELECT q.* FROM lead_qualifications q
           JOIN call_logs l ON l.id=q.call_log_id
           WHERE l.tenant_id=%s ORDER BY q.id""", (tenant_id,),
    )
    datasets["lead_qualifications"] = cursor.fetchall()

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "tenant-data.json",
            json.dumps(datasets, ensure_ascii=False, default=str, indent=2),
        )
    return output.getvalue()


def preview_expired_call_content(db: Any, tenant_id: int) -> dict[str, int]:
    cursor = db.cursor()
    cursor.execute(
        """SELECT COUNT(*) AS calls,
                  SUM(CASE WHEN COALESCE(provider_recording_id,recording_sid) IS NOT NULL THEN 1 ELSE 0 END) AS recordings,
                  SUM(CASE WHEN transcript IS NOT NULL OR summary IS NOT NULL OR quick_summary IS NOT NULL THEN 1 ELSE 0 END) AS content
           FROM call_logs
           WHERE tenant_id=%s AND recording_retention_until IS NOT NULL
             AND recording_retention_until<=NOW()
             AND (provider_recording_id IS NOT NULL OR recording_sid IS NOT NULL
                  OR transcript IS NOT NULL OR summary IS NOT NULL OR quick_summary IS NOT NULL
                  OR EXISTS (SELECT 1 FROM realtime_usage ru
                             WHERE ru.call_log_id=call_logs.id AND ru.tenant_id=%s)
                  OR EXISTS (SELECT 1 FROM conversations cv
                             WHERE cv.customer_id=call_logs.customer_id AND cv.call_sid=call_logs.call_sid))""",
        (tenant_id, tenant_id),
    )
    row = cursor.fetchone() or {}
    return {key: int(row.get(key) or 0) for key in ("calls", "recordings", "content")}


def purge_expired_call_content(db: Any, tenant_id: int) -> dict[str, int]:
    """Delete expired provider recordings and scrub local conversation content.

    Cost/status/duration records, customer records, suppression entries,
    campaigns, and audit history are retained. Failed provider deletes keep
    only the provider recording ID so an operator can retry; the application
    blocks playback once the expiry date has passed.
    """
    cursor = db.cursor()
    cursor.execute(
        """SELECT id,customer_id,call_sid,provider_recording_id,recording_sid
           FROM call_logs WHERE tenant_id=%s AND recording_retention_until IS NOT NULL
             AND recording_retention_until<=NOW()
             AND (provider_recording_id IS NOT NULL OR recording_sid IS NOT NULL
                  OR transcript IS NOT NULL OR summary IS NOT NULL OR quick_summary IS NOT NULL
                  OR EXISTS (SELECT 1 FROM realtime_usage ru
                             WHERE ru.call_log_id=call_logs.id AND ru.tenant_id=%s)
                  OR EXISTS (SELECT 1 FROM conversations cv
                             WHERE cv.customer_id=call_logs.customer_id AND cv.call_sid=call_logs.call_sid))
           ORDER BY id LIMIT 500""",
        (tenant_id, tenant_id),
    )
    rows = cursor.fetchall()
    counts = {"calls_scrubbed": 0, "recordings_deleted": 0, "recording_delete_failures": 0}
    if not rows:
        return counts

    provider = None
    for row in rows:
        recording_id = row.get("provider_recording_id") or row.get("recording_sid")
        deleted = not recording_id
        if recording_id:
            try:
                if provider is None:
                    from app.services.telephony import get_telephony_provider
                    provider = get_telephony_provider(db, tenant_id)
                provider.delete_recording(str(recording_id))
                deleted = True
                counts["recordings_deleted"] += 1
            except Exception:
                counts["recording_delete_failures"] += 1

        cursor.execute(
            "DELETE FROM realtime_usage WHERE call_log_id=%s AND tenant_id=%s",
            (row["id"], tenant_id),
        )
        if row.get("call_sid"):
            cursor.execute(
                "DELETE FROM conversations WHERE customer_id=%s AND call_sid=%s",
                (row["customer_id"], row["call_sid"]),
            )
        cursor.execute(
            "DELETE FROM lead_qualifications WHERE call_log_id=%s AND customer_id=%s",
            (row["id"], row["customer_id"]),
        )
        if deleted:
            cursor.execute(
                """UPDATE call_logs SET transcript=NULL,summary=NULL,quick_summary=NULL,
                   provider_recording_id=NULL,recording_sid=NULL
                   WHERE id=%s AND tenant_id=%s""",
                (row["id"], tenant_id),
            )
        else:
            # Keep the failed provider ID for retry, but never keep playback
            # eligible or retain local call content beyond its deadline.
            cursor.execute(
                """UPDATE call_logs SET transcript=NULL,summary=NULL,quick_summary=NULL
                   WHERE id=%s AND tenant_id=%s""",
                (row["id"], tenant_id),
            )
        counts["calls_scrubbed"] += 1
    db.commit()
    return counts
