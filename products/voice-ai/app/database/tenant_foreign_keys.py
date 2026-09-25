"""Give every tenant-scoped table a foreign key to tenants(id).

BUG-007: 13-14 tenant-scoped tables (app_users, customers, campaigns, call_logs,
audit_logs, suppression_list, bulk_upload_rows, knowledge_chunks, ...) declared
`tenant_id INT NOT NULL` with no FOREIGN KEY, so nothing at the database level
stopped a row pointing at a tenant that does not exist, and deleting a tenant left
its data behind. Only tenant_memberships and crm_outbox_events had the constraint.

The tables are discovered from information_schema (so a table added later is
covered too) rather than hard-coded. This runs at every boot and is designed
never to block startup:

* a table that already has a tenant foreign key is left alone (idempotent);
* a table that already contains orphan rows (tenant_id with no matching tenant) is
  SKIPPED and reported -- adding the constraint would fail, and silently deleting
  someone's data is not this function's call. Fix the orphans, then re-run;
* any other failure (column type mismatch, lock timeout) is caught, reported and
  the remaining tables are still processed.

Deleting a tenant that still owns rows is now refused by the database (RESTRICT).
Set DB_ENFORCE_TENANT_FKS=0 to skip the step entirely.
"""

from __future__ import annotations

import os
from typing import Any

_TABLES_WITHOUT_TENANT_FK = """
    SELECT c.TABLE_NAME AS table_name
    FROM information_schema.COLUMNS c
    JOIN information_schema.TABLES t
      ON t.TABLE_SCHEMA = c.TABLE_SCHEMA AND t.TABLE_NAME = c.TABLE_NAME AND t.TABLE_TYPE = 'BASE TABLE'
    WHERE c.TABLE_SCHEMA = DATABASE() AND c.COLUMN_NAME = 'tenant_id' AND c.TABLE_NAME <> 'tenants'
      AND NOT EXISTS (
        SELECT 1 FROM information_schema.KEY_COLUMN_USAGE k
        WHERE k.TABLE_SCHEMA = c.TABLE_SCHEMA AND k.TABLE_NAME = c.TABLE_NAME
          AND k.COLUMN_NAME = 'tenant_id' AND k.REFERENCED_TABLE_NAME = 'tenants'
      )
    ORDER BY c.TABLE_NAME
"""


def _enabled() -> bool:
    return (os.getenv("DB_ENFORCE_TENANT_FKS", "1").strip().lower() not in {"0", "false", "no", "off"})


def _quote(identifier: str) -> str:
    return "`" + identifier.replace("`", "``") + "`"


def ensure_tenant_foreign_keys(cursor: Any) -> dict:
    """Add the missing tenant foreign keys. Returns {"added": [...], "skipped_orphans": {table: n}, "failed": {table: error}}."""
    report: dict = {"added": [], "skipped_orphans": {}, "failed": {}}
    if not _enabled():
        return report
    cursor.execute(_TABLES_WITHOUT_TENANT_FK)
    tables = [row["table_name"] if isinstance(row, dict) else row[0] for row in cursor.fetchall()]
    for table in tables:
        quoted = _quote(table)
        try:
            cursor.execute(
                f"SELECT COUNT(*) AS orphans FROM {quoted} x LEFT JOIN tenants ON tenants.id = x.tenant_id "
                "WHERE x.tenant_id IS NOT NULL AND tenants.id IS NULL"
            )
            row = cursor.fetchone()
            orphans = int((row["orphans"] if isinstance(row, dict) else row[0]) or 0)
            if orphans:
                report["skipped_orphans"][table] = orphans
                print(f"[DB] tenant foreign key skipped for {table}: {orphans} row(s) reference a missing tenant")
                continue
            cursor.execute(
                f"ALTER TABLE {quoted} ADD CONSTRAINT {_quote('fk_' + table + '_tenant')} "
                "FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT"
            )
            report["added"].append(table)
        except Exception as exc:  # never let a constraint problem stop the app from booting
            report["failed"][table] = f"{type(exc).__name__}: {exc}"[:200]
            print(f"[DB] tenant foreign key failed for {table}: {type(exc).__name__}")
    if report["added"]:
        print(f"[DB] tenant foreign keys added: {', '.join(report['added'])}")
    return report
