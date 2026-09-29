import io
import json
import zipfile
import unittest
from unittest.mock import MagicMock, patch

from app.services.data_lifecycle_service import (
    export_tenant_data, preview_expired_call_content, purge_expired_call_content,
)
from app.services.shared_usage_service import record_shared_service_usage


class _TenantEchoCursor:
    def __init__(self):
        self.sql = ""
        self.args = ()

    def execute(self, sql, args=()):
        self.sql, self.args = sql, args

    def fetchone(self):
        return {"id": self.args[0], "name": f"Tenant {self.args[0]}",
                "slug": f"tenant-{self.args[0]}", "plan_code": "trial",
                "data_retention_days": 90}

    def fetchall(self):
        # Emulate a DB where each tenant predicate returns only that tenant's
        # records. Every SELECT during export must pass the authenticated ID.
        if "WHERE" in self.sql.upper():
            return [{"tenant_id": self.args[0]}]
        return []


class SharedUsageTenantIsolationTests(unittest.TestCase):
    def test_shared_sheets_reads_use_each_tenants_sheet_and_data(self):
        """A shared Google identity must not reuse another tenant's sheet."""
        from app.services import google_sheets_service as sheets

        records_by_sheet = {
            "tenant-11-private": [["Name", "Phone"], ["Tenant Eleven", "111"]],
            "tenant-22-private": [["Name", "Phone"], ["Tenant Twenty Two", "222"]],
        }
        opened = []

        class FakeSheet:
            def __init__(self, sheet_id):
                self.sheet_id = sheet_id

            def get_all_values(self):
                return records_by_sheet[self.sheet_id]

        class FakeSpreadsheet:
            def __init__(self, sheet_id):
                self.sheet_id = sheet_id

            def get_worksheet(self, _index):
                return FakeSheet(self.sheet_id)

        class FakeClient:
            def open_by_key(self, sheet_id):
                opened.append(sheet_id)
                return FakeSpreadsheet(sheet_id)

        metered = []
        urls = {
            11: "https://docs.google.com/spreadsheets/d/tenant-11-private/edit",
            22: "https://docs.google.com/spreadsheets/d/tenant-22-private/edit",
        }
        with patch.object(sheets, "_ensure_time_sync"), \
             patch.object(sheets, "load_service_account_credentials", return_value=object()), \
             patch.object(sheets.gspread, "authorize", return_value=FakeClient()), \
             patch.object(sheets, "_record_tenant_sheet_usage",
                          side_effect=lambda tenant_id, url, operation: metered.append(
                              (tenant_id, url, operation))):
            results = {
                tenant_id: sheets.read_sheet_data(url, tenant_id)
                for tenant_id, url in urls.items()
            }

        self.assertEqual(["tenant-11-private", "tenant-22-private"], opened)
        self.assertEqual("Tenant Eleven", results[11][0]["name"])
        self.assertEqual("111", results[11][0]["phone"])
        self.assertEqual("Tenant Twenty Two", results[22][0]["name"])
        self.assertEqual("222", results[22][0]["phone"])
        self.assertNotIn("Tenant Twenty Two", repr(results[11]))
        self.assertNotIn("Tenant Eleven", repr(results[22]))
        self.assertEqual([(11, urls[11], "read"), (22, urls[22], "read")], metered)

    def test_shared_sheets_metering_persists_distinct_rows_for_two_tenants(self):
        """The service account is shared, but metering must remain tenant-local.

        Exercise the real usage-ledger insert (not a mocked recorder) for two
        workspaces reading different sheets. The ledger may retain an opaque
        sheet digest, never the URL or its document ID.
        """
        from app.services import google_sheets_service as sheets

        db = MagicMock()
        urls = {
            11: "https://docs.google.com/spreadsheets/d/tenant-11-private/edit",
            22: "https://docs.google.com/spreadsheets/d/tenant-22-private/edit",
        }
        with patch("app.database.db.get_db_connection", return_value=db):
            for tenant_id, url in urls.items():
                sheets._record_tenant_sheet_usage(tenant_id, url, "read")

        inserts = [
            call for call in db.cursor.return_value.execute.call_args_list
            if "INSERT INTO shared_service_usage" in call.args[0]
        ]
        self.assertEqual(2, len(inserts))
        rows = [call.args[1] for call in inserts]
        self.assertEqual([11, 22], [row[0] for row in rows])
        self.assertEqual(["google", "google"], [row[1] for row in rows])
        self.assertEqual(["sheets", "sheets"], [row[2] for row in rows])
        self.assertEqual(["read", "read"], [row[3] for row in rows])
        self.assertEqual(["success", "success"], [row[-1] for row in rows])
        self.assertNotEqual(rows[0][-2], rows[1][-2])
        serialized_rows = repr(rows)
        self.assertNotIn("tenant-11-private", serialized_rows)
        self.assertNotIn("tenant-22-private", serialized_rows)

    def test_usage_rows_are_explicitly_tagged_with_each_consuming_tenant(self):
        calls = []
        for tenant_id in (11, 22):
            db = MagicMock()
            cursor = MagicMock()
            db.cursor.return_value = cursor
            record_shared_service_usage(
                db, tenant_id=tenant_id, provider="google", service="sheets",
                operation="read", resource_id=f"opaque-{tenant_id}",
            )
            calls.append(cursor.execute.call_args.args[1])
        self.assertEqual(calls[0][0], 11)
        self.assertEqual(calls[1][0], 22)
        self.assertNotEqual(calls[0][0], calls[1][0])

    def test_shared_usage_rejects_missing_or_invalid_tenant(self):
        with self.assertRaises(ValueError):
            record_shared_service_usage(MagicMock(), tenant_id=0, provider="openai",
                                        service="text", operation="chat")

    def test_sheet_audit_uses_tenant_and_does_not_persist_sheet_url(self):
        from app.services import google_sheets_service as sheets
        urls = "https://docs.google.com/spreadsheets/d/private-sheet-id/edit"
        for tenant_id in (11, 22):
            db = MagicMock()
            with patch("app.database.db.get_db_connection", return_value=db), \
                 patch("app.services.shared_usage_service.record_shared_service_usage") as record:
                sheets._record_tenant_sheet_usage(tenant_id, urls, "read")
            kwargs = record.call_args.kwargs
            self.assertEqual(kwargs["tenant_id"], tenant_id)
            self.assertNotEqual(kwargs["resource_id"], urls)
            self.assertNotIn("private-sheet-id", kwargs["resource_id"])

    def test_export_queries_and_rows_are_isolated_for_two_tenants(self):
        for tenant_id in (11, 22):
            cursor = _TenantEchoCursor()
            db = MagicMock()
            db.cursor.return_value = cursor
            archive_bytes = export_tenant_data(db, tenant_id)
            with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
                payload = json.loads(archive.read("tenant-data.json"))
            self.assertEqual(payload["tenant"]["id"], tenant_id)
            for key, rows in payload.items():
                if isinstance(rows, list):
                    self.assertTrue(all(row.get("tenant_id") == tenant_id for row in rows), key)

    def test_retention_preview_is_tenant_scoped(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.return_value = {"calls": 2, "recordings": 1, "content": 2}
        self.assertEqual(preview_expired_call_content(db, 22),
                         {"calls": 2, "recordings": 1, "content": 2})
        sql, args = cursor.execute.call_args.args
        self.assertIn("tenant_id=%s", sql)
        self.assertEqual(args, (22, 22))

    def test_retention_scrub_targets_only_the_requested_tenant(self):
        from app.services import data_lifecycle_service
        for tenant_id in (11, 22):
            cursor = MagicMock()
            cursor.fetchall.return_value = [{
                "id": tenant_id * 10, "customer_id": tenant_id * 100,
                "call_sid": f"call-{tenant_id}", "provider_recording_id": None,
                "recording_sid": None,
            }]
            db = MagicMock()
            db.cursor.return_value = cursor
            counts = purge_expired_call_content(db, tenant_id)
            self.assertEqual(counts["calls_scrubbed"], 1)
            delete_usage = next(
                call for call in cursor.execute.call_args_list
                if "DELETE FROM realtime_usage" in call.args[0]
            )
            self.assertEqual(delete_usage.args[1], (tenant_id * 10, tenant_id))
            scrub_call = next(
                call for call in cursor.execute.call_args_list
                if "UPDATE call_logs SET transcript=NULL" in call.args[0]
            )
            self.assertEqual(scrub_call.args[1], (tenant_id * 10, tenant_id))


if __name__ == "__main__":
    unittest.main()
