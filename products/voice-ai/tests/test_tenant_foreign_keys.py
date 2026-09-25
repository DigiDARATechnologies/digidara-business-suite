"""BUG-007 (Voice AI Bugs, Medium): tenant_id had no foreign key in 13-14 tenant-scoped tables.

Only tenant_memberships / crm_outbox_events referenced tenants(id); app_users,
customers, campaigns, call_logs, audit_logs, suppression_list, bulk_upload_rows,
knowledge_chunks, ... did not, so the database could not stop a row pointing at a
tenant that does not exist. ensure_tenant_foreign_keys() adds the constraint to
every table that has a tenant_id column and no tenant FK -- without ever blocking
boot. (Verified separately against MySQL 8: init_db on a fresh database adds 15,
a second run adds none, an orphan row makes that one table be skipped and reported.)
"""

import os
import re
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.database import tenant_foreign_keys as fks


def _cursor(tables, orphans=None, alter_errors=None):
    """A scripted cursor: information_schema returns `tables`; orphan counts per table."""
    orphans = orphans or {}
    alter_errors = alter_errors or {}
    cursor = MagicMock()
    executed = []
    state = {"last_table": None}

    def execute(sql, params=()):
        executed.append(sql)
        table = re.search(r"FROM `(\w+)` x", sql) or re.search(r"ALTER TABLE `(\w+)`", sql)
        state["last_table"] = table.group(1) if table else None
        if sql.lstrip().startswith("ALTER TABLE") and state["last_table"] in alter_errors:
            raise alter_errors[state["last_table"]]

    cursor.execute.side_effect = execute
    cursor.fetchall.side_effect = lambda: [{"table_name": t} for t in tables]
    cursor.fetchone.side_effect = lambda: {"orphans": orphans.get(state["last_table"], 0)}
    cursor.executed = executed
    return cursor


class EnsureTenantForeignKeysTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"DB_ENFORCE_TENANT_FKS": "1"})
        env.start()
        self.addCleanup(env.stop)

    def test_adds_a_foreign_key_to_every_table_that_lacks_one(self):
        cursor = _cursor(["app_users", "customers", "call_logs"])
        report = fks.ensure_tenant_foreign_keys(cursor)
        self.assertEqual(["app_users", "customers", "call_logs"], report["added"])
        alters = [sql for sql in cursor.executed if sql.startswith("ALTER TABLE")]
        self.assertEqual(3, len(alters))
        for sql in alters:
            self.assertIn("FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT", sql)
        self.assertIn("`fk_customers_tenant`", alters[1])

    def test_nothing_to_do_when_every_table_already_has_the_constraint(self):
        cursor = _cursor([])
        report = fks.ensure_tenant_foreign_keys(cursor)
        self.assertEqual({"added": [], "skipped_orphans": {}, "failed": {}}, report)
        self.assertFalse([sql for sql in cursor.executed if sql.startswith("ALTER")])

    def test_a_table_with_orphan_rows_is_skipped_and_reported_not_altered(self):
        cursor = _cursor(["customers", "suppression_list", "campaigns"], orphans={"suppression_list": 3})
        report = fks.ensure_tenant_foreign_keys(cursor)
        self.assertEqual(["customers", "campaigns"], report["added"])
        self.assertEqual({"suppression_list": 3}, report["skipped_orphans"])
        self.assertFalse([sql for sql in cursor.executed if sql.startswith("ALTER TABLE `suppression_list`")])

    def test_a_failing_alter_never_stops_the_remaining_tables_or_raises(self):
        cursor = _cursor(["a", "b", "c"], alter_errors={"b": RuntimeError("lock wait timeout")})
        report = fks.ensure_tenant_foreign_keys(cursor)
        self.assertEqual(["a", "c"], report["added"])
        self.assertIn("RuntimeError", report["failed"]["b"])

    def test_it_can_be_switched_off(self):
        for value in ("0", "false", "no", "off"):
            with self.subTest(value=value), patch.dict(os.environ, {"DB_ENFORCE_TENANT_FKS": value}):
                cursor = _cursor(["customers"])
                self.assertEqual({"added": [], "skipped_orphans": {}, "failed": {}}, fks.ensure_tenant_foreign_keys(cursor))
                cursor.execute.assert_not_called()

    def test_table_names_are_quoted(self):
        self.assertEqual("`odd``name`", fks._quote("odd`name"))

    def test_tuple_rows_are_understood_too(self):
        cursor = MagicMock()
        cursor.fetchall.return_value = [("customers",)]
        cursor.fetchone.return_value = (0,)
        self.assertEqual(["customers"], fks.ensure_tenant_foreign_keys(cursor)["added"])

    def test_discovery_query_targets_tenant_id_columns_but_not_tenants_itself_or_views(self):
        sql = fks._TABLES_WITHOUT_TENANT_FK
        self.assertIn("COLUMN_NAME = 'tenant_id'", sql)
        self.assertIn("TABLE_NAME <> 'tenants'", sql)
        self.assertIn("TABLE_TYPE = 'BASE TABLE'", sql)
        self.assertIn("REFERENCED_TABLE_NAME = 'tenants'", sql)


class WiredIntoStartupTests(unittest.TestCase):
    def test_init_db_calls_it_and_swallows_any_error(self):
        source = Path("app/database/db.py").read_text(encoding="utf-8")
        self.assertIn("ensure_tenant_foreign_keys(cursor)", source)
        self.assertRegex(source, r"except Exception as exc:\s*\n\s*print\(f\"\[DB\] tenant foreign keys not applied")


if __name__ == "__main__":
    unittest.main()
