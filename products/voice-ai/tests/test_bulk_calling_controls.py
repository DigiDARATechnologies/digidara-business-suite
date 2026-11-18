"""Bulk Calling controls: stop one number, stop all remaining, resume, hang up.

Runs the real service functions and endpoints against an in-memory SQL
database (MySQL-style `%s` SQL translated for SQLite).
"""

import sqlite3
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import call as call_api
from app.services import bulk_upload_service, telephony_service

TENANT_A = {"tenant_id": 1}
TENANT_B = {"tenant_id": 2}


class _Cursor:
    def __init__(self, connection):
        self._cursor = connection.cursor()
        self.rowcount = -1

    def execute(self, sql, params=()):
        self._cursor.execute(sql.replace("%s", "?"), params)
        self.rowcount = self._cursor.rowcount

    def _dict(self, row):
        return None if row is None else {c[0]: v for c, v in zip(self._cursor.description, row)}

    def fetchall(self):
        return [self._dict(r) for r in self._cursor.fetchall()]

    def fetchone(self):
        return self._dict(self._cursor.fetchone())


class MysqlShapedSqlite:
    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.executescript(
            """CREATE TABLE bulk_upload_rows (
                   upload_id TEXT, tenant_id INT, campaign_id INT, row_index INT, name TEXT, phone TEXT,
                   language TEXT, investigated_course TEXT, internship_or_course TEXT, course_duration TEXT,
                   status TEXT, source_filename TEXT);
               CREATE TABLE call_logs (
                   id INTEGER PRIMARY KEY, tenant_id INT, sheet_url TEXT, sheet_row INT, provider TEXT,
                   provider_call_id TEXT, provider_request_id TEXT, call_sid TEXT, status TEXT);"""
        )

    def cursor(self):
        return _Cursor(self.connection)

    def commit(self):
        self.connection.commit()

    def close(self):
        pass


class BulkCallingControlsTests(unittest.TestCase):
    def setUp(self):
        self.db = MysqlShapedSqlite()
        self.reference = bulk_upload_service.create_batch(
            self.db, 1, 5, "leads.csv",
            [{"row_number": n, "name": f"Lead {n}", "phone": f"900000000{n}"} for n in (2, 3, 4)],
        )
        self.upload_id = self.reference[len(bulk_upload_service.UPLOAD_PREFIX):]
        patcher = patch("app.database.db.get_db_connection", return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

    def statuses(self, tenant_id=1):
        return [r["status"] for r in bulk_upload_service.read_rows(self.reference, tenant_id=tenant_id)]

    def set_status(self, row, status):
        self.db.connection.execute(
            "UPDATE bulk_upload_rows SET status=? WHERE upload_id=? AND row_index=?", (status, self.upload_id, row)
        )

    # ---- stop one number ---------------------------------------------------

    def test_stop_marks_a_pending_row_cancelled(self):
        self.set_status(3, "queue")
        result = call_api.stop_bulk_upload_row(self.upload_id, 3, user=TENANT_A, db=self.db)
        self.assertEqual("cancelled", result["status"])
        self.assertEqual(["", "cancelled", ""], self.statuses())

    def test_stop_refuses_a_row_being_called_and_points_to_hang_up(self):
        self.set_status(2, "ongoing")
        with self.assertRaises(HTTPException) as raised:
            call_api.stop_bulk_upload_row(self.upload_id, 2, user=TENANT_A, db=self.db)
        self.assertEqual(409, raised.exception.status_code)
        self.assertIn("Hang up", raised.exception.detail)
        self.assertEqual("ongoing", self.statuses()[0])

    def test_stop_refuses_an_already_called_row(self):
        self.set_status(2, "completed")
        with self.assertRaises(HTTPException) as raised:
            call_api.stop_bulk_upload_row(self.upload_id, 2, user=TENANT_A, db=self.db)
        self.assertEqual(409, raised.exception.status_code)
        self.assertEqual("completed", self.statuses()[0])

    def test_another_tenant_cannot_stop_rows(self):
        with self.assertRaises(HTTPException) as raised:
            call_api.stop_bulk_upload_row(self.upload_id, 3, user=TENANT_B, db=self.db)
        self.assertEqual(404, raised.exception.status_code)
        self.assertEqual(["", "", ""], self.statuses())

    # ---- stop all remaining -----------------------------------------------

    def test_stop_all_cancels_only_pending_rows(self):
        self.set_status(2, "ongoing")
        self.set_status(3, "queue")
        result = call_api.stop_bulk_upload(self.upload_id, user=TENANT_A, db=self.db)
        self.assertEqual({"stopped": 2}, result)
        self.assertEqual(["ongoing", "cancelled", "cancelled"], self.statuses())

    def test_stop_all_is_404_for_another_tenant(self):
        with self.assertRaises(HTTPException) as raised:
            call_api.stop_bulk_upload(self.upload_id, user=TENANT_B, db=self.db)
        self.assertEqual(404, raised.exception.status_code)
        self.assertEqual(["", "", ""], self.statuses())

    # ---- the stop-versus-dial race -------------------------------------------

    def test_queue_marker_does_not_undo_a_stop(self):
        bulk_upload_service.stop_row(self.db, self.upload_id, 3, tenant_id=1)
        bulk_upload_service.update_status(self.reference, 3, "queue", tenant_id=1)
        bulk_upload_service.update_status(self.reference, 3, "ongoing", tenant_id=1)
        self.assertEqual("cancelled", self.statuses()[1])

    def test_final_call_outcome_still_overwrites_a_hung_up_row(self):
        self.set_status(2, "canceled")
        bulk_upload_service.update_status(self.reference, 2, "completed", tenant_id=1)
        self.assertEqual("completed", self.statuses()[0])

    def test_claim_fails_for_a_row_stopped_after_it_was_read(self):
        bulk_upload_service.stop_row(self.db, self.upload_id, 2, tenant_id=1)
        self.assertFalse(bulk_upload_service.claim_row_for_calling(self.reference, 2, tenant_id=1))
        self.assertTrue(bulk_upload_service.claim_row_for_calling(self.reference, 3, tenant_id=1))
        self.assertEqual(["cancelled", "calling", ""], self.statuses())

    def test_dialler_skips_a_row_stopped_between_read_and_dial(self):
        rows_as_read = bulk_upload_service.read_rows(self.reference, tenant_id=1)  # all pending
        bulk_upload_service.stop_row(self.db, self.upload_id, 2, tenant_id=1)
        with patch.object(bulk_upload_service, "read_rows", return_value=rows_as_read), \
             patch("app.services.customer_service.upsert_customer", side_effect=[11, 12]), \
             patch.object(telephony_service, "is_suppressed", return_value=False), \
             patch.object(telephony_service, "bulk_attempt_limit_reached", return_value=False), \
             patch.object(telephony_service, "start_outbound_call") as dial:
            telephony_service.trigger_next_queued_call(self.reference, 5, 1)
        dial.assert_called_once()
        self.assertEqual("9000000003", dial.call_args.args[3], "row 2 was stopped; row 3 must be dialled")
        self.assertEqual(["cancelled", "calling", ""], self.statuses())

    # ---- resume -----------------------------------------------------------------

    def test_resume_one_row_requeues_it_and_starts_an_idle_queue(self):
        self.set_status(2, "completed")
        self.set_status(3, "cancelled")
        self.set_status(4, "cancelled")
        with patch("app.services.plan_service.check_bulk_calling_available"), \
             patch.object(bulk_upload_service, "has_active_call", return_value=False), \
             patch("threading.Thread") as thread:
            result = call_api.resume_bulk_upload(self.upload_id, row_index=3, user=TENANT_A, db=self.db)
        self.assertEqual({"resumed": 1, "started": True}, result)
        self.assertEqual(["completed", "", "cancelled"], self.statuses())
        self.assertIs(telephony_service.trigger_next_queued_call, thread.call_args.kwargs["target"])
        self.assertEqual((self.reference, 5, 1), thread.call_args.kwargs["args"])

    def test_resume_all_does_not_start_a_second_dialler_while_a_call_is_live(self):
        self.set_status(2, "ongoing")
        self.set_status(3, "cancelled")
        self.set_status(4, "canceled")
        with patch("app.services.plan_service.check_bulk_calling_available"), \
             patch.object(bulk_upload_service, "has_active_call", return_value=True), \
             patch("threading.Thread") as thread:
            result = call_api.resume_bulk_upload(self.upload_id, row_index=None, user=TENANT_A, db=self.db)
        self.assertEqual({"resumed": 2, "started": False}, result)
        thread.assert_not_called()
        self.assertEqual(["ongoing", "", ""], self.statuses())

    def test_resume_with_nothing_stopped_is_409(self):
        with patch("app.services.plan_service.check_bulk_calling_available"):
            with self.assertRaises(HTTPException) as raised:
                call_api.resume_bulk_upload(self.upload_id, row_index=None, user=TENANT_A, db=self.db)
        self.assertEqual(409, raised.exception.status_code)

    def test_resume_is_404_for_another_tenant(self):
        self.set_status(3, "cancelled")
        with self.assertRaises(HTTPException) as raised:
            call_api.resume_bulk_upload(self.upload_id, row_index=None, user=TENANT_B, db=self.db)
        self.assertEqual(404, raised.exception.status_code)
        self.assertEqual("cancelled", self.statuses()[1])

    # ---- hang up ------------------------------------------------------------------

    def add_call_log(self, row, status, tenant_id=1, call_id="CALL-1"):
        self.db.connection.execute(
            "INSERT INTO call_logs (tenant_id, sheet_url, sheet_row, provider, provider_call_id, status) "
            "VALUES (?,?,?,?,?,?)",
            (tenant_id, self.reference, row, "plivo", call_id, status),
        )

    def test_hang_up_terminates_the_rows_live_call(self):
        self.add_call_log(2, "in-progress")
        provider = MagicMock()
        with patch.object(call_api, "get_telephony_provider", return_value=provider), \
             patch.object(call_api.call_log_service, "update_call_log_status") as mark:
            result = call_api.hangup_bulk_upload_row(self.upload_id, 2, user=TENANT_A, db=self.db)
        self.assertEqual("canceled", result["status"])
        provider.terminate_call.assert_called_once_with(call_id="CALL-1", request_id=None)
        mark.assert_called_once_with(self.db, "CALL-1", "canceled")

    def test_hang_up_with_no_live_call_is_409_and_touches_nothing(self):
        self.add_call_log(2, "completed")
        provider = MagicMock()
        with patch.object(call_api, "get_telephony_provider", return_value=provider):
            with self.assertRaises(HTTPException) as raised:
                call_api.hangup_bulk_upload_row(self.upload_id, 2, user=TENANT_A, db=self.db)
        self.assertEqual(409, raised.exception.status_code)
        provider.terminate_call.assert_not_called()

    def test_another_tenant_cannot_hang_up(self):
        self.add_call_log(2, "in-progress")
        provider = MagicMock()
        with patch.object(call_api, "get_telephony_provider", return_value=provider):
            with self.assertRaises(HTTPException) as raised:
                call_api.hangup_bulk_upload_row(self.upload_id, 2, user=TENANT_B, db=self.db)
        self.assertEqual(409, raised.exception.status_code)
        provider.terminate_call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
