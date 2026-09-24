"""BUG-002 (Voice AI Bugs, High, Security): cross-tenant access to uploaded lead batches (BOLA).

read_rows / update_status / build_results_workbook used to filter on upload_id
alone, so any authenticated user holding another tenant's `upload:<uuid>`
reference (from a log, screenshot or CRM export) could read that tenant's lead
names/phones/statuses, export them with call outcomes, and overwrite row
statuses. These tests run the real functions against a real SQL database.
"""

import io
import sqlite3
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from openpyxl import load_workbook

from app.api.call import bulk_upload_export, sheet_status
from app.services import bulk_upload_service

TENANT_A = {"tenant_id": 1}
TENANT_B = {"tenant_id": 2}


class _Cursor:
    def __init__(self, connection):
        self._cursor = connection.cursor()

    def execute(self, sql, params=()):
        self._cursor.execute(sql.replace("%s", "?"), params)
        self.lastrowid = self._cursor.lastrowid

    def _dict(self, row):
        return None if row is None else {c[0]: v for c, v in zip(self._cursor.description, row)}

    def fetchall(self):
        return [self._dict(r) for r in self._cursor.fetchall()]

    def fetchone(self):
        return self._dict(self._cursor.fetchone())


class MysqlShapedSqlite:
    """Runs the service's `%s`-style SQL on an in-memory SQLite database."""

    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.executescript(
            """CREATE TABLE bulk_upload_rows (
                   upload_id TEXT, tenant_id INT, campaign_id INT, row_index INT, name TEXT, phone TEXT,
                   language TEXT, investigated_course TEXT, internship_or_course TEXT, course_duration TEXT,
                   status TEXT, source_filename TEXT);
               CREATE TABLE call_logs (
                   sheet_url TEXT, sheet_row INT, tenant_id INT, status TEXT, duration INT, summary TEXT,
                   lead_score INT, qualification TEXT, lead_status TEXT, followup_date TEXT, joining_date TEXT);"""
        )

    def cursor(self):
        return _Cursor(self.connection)

    def commit(self):
        self.connection.commit()

    def close(self):  # the service closes what get_db_connection() gives it
        pass


class BulkUploadTenantIsolationTests(unittest.TestCase):
    def setUp(self):
        self.db = MysqlShapedSqlite()
        self.reference = bulk_upload_service.create_batch(
            self.db, 1, 5, "leads.csv",
            [
                {"row_number": 2, "name": "Asha", "phone": "9000000001", "language": "tamil"},
                {"row_number": 3, "name": "Bala", "phone": "9000000002", "language": "english"},
            ],
        )
        patcher = patch("app.database.db.get_db_connection", return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_owner_can_read_its_own_batch(self):
        rows = bulk_upload_service.read_rows(self.reference, tenant_id=1)
        self.assertEqual(["Asha", "Bala"], [row["name"] for row in rows])

    def test_another_tenant_reads_nothing(self):
        self.assertEqual([], bulk_upload_service.read_rows(self.reference, tenant_id=2))

    def test_another_tenant_cannot_overwrite_row_statuses(self):
        bulk_upload_service.update_status(self.reference, 2, "do_not_call", tenant_id=2)
        bulk_upload_service.update_feedback(self.reference, 3, {"status": "completed"}, tenant_id=2)
        statuses = [row["status"] for row in bulk_upload_service.read_rows(self.reference, tenant_id=1)]
        self.assertEqual(["", ""], statuses, "tenant B's writes must not touch tenant A's rows")

    def test_the_owner_can_still_update_its_rows(self):
        bulk_upload_service.update_status(self.reference, 2, "calling", tenant_id=1)
        bulk_upload_service.update_feedback(self.reference, 3, {"status": "completed"}, tenant_id=1)
        statuses = [row["status"] for row in bulk_upload_service.read_rows(self.reference, tenant_id=1)]
        self.assertEqual(["calling", "completed"], statuses)

    def test_upload_exists_is_tenant_scoped(self):
        self.assertTrue(bulk_upload_service.upload_exists(self.db, self.reference, tenant_id=1))
        self.assertFalse(bulk_upload_service.upload_exists(self.db, self.reference, tenant_id=2))
        self.assertFalse(bulk_upload_service.upload_exists(self.db, "upload:does-not-exist", tenant_id=1))

    def _sheet_rows(self, workbook_bytes):
        return list(load_workbook(io.BytesIO(workbook_bytes)).active.iter_rows(values_only=True))[1:]

    def test_export_workbook_only_contains_the_callers_rows(self):
        mine = self._sheet_rows(bulk_upload_service.build_results_workbook(self.db, self.reference, tenant_id=1))
        theirs = self._sheet_rows(bulk_upload_service.build_results_workbook(self.db, self.reference, tenant_id=2))
        self.assertEqual(2, len(mine))
        self.assertEqual([], theirs)

    def test_export_does_not_join_another_tenants_call_logs(self):
        # tenant B has a call log that happens to carry the same sheet_url and row
        self.db.connection.execute(
            "INSERT INTO call_logs (sheet_url, sheet_row, tenant_id, status, summary) VALUES (?,?,?,?,?)",
            (self.reference, 2, 2, "completed", "TENANT B SECRET SUMMARY"),
        )
        rows = self._sheet_rows(bulk_upload_service.build_results_workbook(self.db, self.reference, tenant_id=1))
        self.assertNotIn("TENANT B SECRET SUMMARY", [cell for row in rows for cell in row])

    # ---- the HTTP-level behavior the ticket retests --------------------------------

    def test_sheet_status_endpoint_returns_no_rows_to_another_tenant(self):
        self.assertEqual(2, len(sheet_status(self.reference, user=TENANT_A)["rows"]))
        self.assertEqual([], sheet_status(self.reference, user=TENANT_B)["rows"])

    def test_export_endpoint_is_404_for_another_tenant_and_for_a_missing_batch(self):
        response = bulk_upload_export(self.reference, user=TENANT_A, db=self.db)
        self.assertEqual(200, response.status_code)
        for reference in (self.reference, "upload:no-such-batch"):
            with self.subTest(reference=reference):
                with self.assertRaises(HTTPException) as raised:
                    bulk_upload_export(reference, user=TENANT_B, db=self.db)
                self.assertEqual(404, raised.exception.status_code)
                self.assertNotIn(reference[len("upload:"):], raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
