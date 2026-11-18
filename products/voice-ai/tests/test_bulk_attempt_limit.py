import sqlite3
import unittest
from unittest.mock import MagicMock, patch

from app.services import telephony_service as service


class SqlCursor:
    def __init__(self, db):
        self.db = db

    def execute(self, sql, params):
        self.result = self.db.execute(sql.replace('%s', '?'), params)

    def fetchone(self):
        return dict(self.result.fetchone())


class BulkAttemptLimitTests(unittest.TestCase):
    def test_budget_is_three_total_attempts_scoped_to_tenant_batch_and_customer(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.execute('CREATE TABLE call_logs (tenant_id INTEGER, sheet_url TEXT, customer_id INTEGER)')
        conn = MagicMock()
        conn.cursor.side_effect = lambda: SqlCursor(db)
        for attempt in range(4):
            self.assertEqual(service.bulk_attempt_limit_reached(conn, 42, 'upload:a', 5), attempt >= 3)
            db.execute('INSERT INTO call_logs VALUES (42, "upload:a", 5)')
        self.assertFalse(service.bulk_attempt_limit_reached(conn, 7, 'upload:a', 5))
        self.assertFalse(service.bulk_attempt_limit_reached(conn, 42, 'upload:b', 5))
        self.assertFalse(service.bulk_attempt_limit_reached(conn, 42, 'upload:a', 6))

    def run_queue(self, source, attempts):
        db = MagicMock()
        db.cursor.return_value.fetchone.side_effect = [{'attempts': n} for n in attempts]
        rows = [{'row_number': 2, 'phone': '9000000001', 'status': 'no-answer'},
                {'row_number': 3, 'phone': '9000000002', 'status': 'queue'}]
        module = 'bulk_upload_service' if source.startswith('upload:') else 'google_sheets_service'
        reader = 'read_rows' if source.startswith('upload:') else 'read_sheet_data'
        writer = 'update_status' if source.startswith('upload:') else 'update_sheet_status'
        with patch('app.database.db.get_db_connection', return_value=db), \
             patch(f'app.services.{module}.{reader}', return_value=rows), \
             patch(f'app.services.{module}.{writer}') as status, \
             patch('app.services.customer_service.upsert_customer', side_effect=[11, 12]), \
             patch('app.services.bulk_upload_service.claim_row_for_calling', return_value=True) as claim, \
             patch.object(service, 'is_suppressed', return_value=False), \
             patch.object(service, 'start_outbound_call') as dial:
            service.trigger_next_queued_call(source, 9, 42)
            # Uploaded files mark the row "calling" through the atomic claim
            # (so a Stop pressed after the read is honoured); Sheets write it.
            if source.startswith('upload:'):
                for call in claim.call_args_list:
                    status(call.args[0], call.args[1], 'calling', **call.kwargs)
            return status, dial, db

    def test_third_no_answer_moves_to_next_customer_for_upload_and_sheet(self):
        for source in ['upload:batch', 'https://docs.google.com/spreadsheets/d/test']:
            with self.subTest(source=source):
                status, dial, db = self.run_queue(source, [3, 0])
                self.assertEqual(dial.call_args.args[2], 12)
                status.assert_any_call(source, 2, 'no-answer', tenant_id=42)
                status.assert_any_call(source, 3, 'calling', tenant_id=42)
                db.close.assert_called_once()

    def test_second_no_answer_allows_third_attempt(self):
        status, dial, _ = self.run_queue('upload:batch', [2])
        self.assertEqual(dial.call_args.args[2], 11)
        status.assert_called_once_with('upload:batch', 2, 'calling', tenant_id=42)

    def test_already_over_limit_never_dials(self):
        status, dial, _ = self.run_queue('upload:batch', [10, 3])
        dial.assert_not_called()
        self.assertEqual(status.call_count, 2)

    def test_manual_restart_of_existing_batch_cannot_reset_budget(self):
        from app.api.call import _trigger_campaign_rows
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {'attempts': 3}
        status = MagicMock()
        feedback = MagicMock()
        with patch.object(service, 'has_verified_tenant_calling_number', return_value=True), \
             patch('app.services.customer_service.upsert_customer', return_value=11), \
             patch.object(service, 'is_suppressed', return_value=False), \
             patch.object(service, 'start_outbound_call') as dial:
            result = _trigger_campaign_rows(db, 42, 9, 'upload:batch',
                [{'row_number': 2, 'phone': '9000000001', 'status': 'queue'}],
                status, feedback, 'uploaded file')
        self.assertEqual(result['calls_triggered'], [])
        dial.assert_not_called()
        feedback.assert_not_called()
        status.assert_called_once_with('upload:batch', 2, 'no-answer')
