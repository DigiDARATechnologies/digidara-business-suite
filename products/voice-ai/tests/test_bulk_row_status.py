"""Bulk calling (Google Sheet / upload) must call every row the app has not
already handled. 2026-10-06: a sheet whose Status column held "Warm Lead" and
"Cold Lead" placed no calls and showed no error, because only empty, pending,
queued and no-answer counted as callable."""

import unittest
from pathlib import Path

from app.services.telephony_service import is_callable_row_status


class CallableRowStatusTests(unittest.TestCase):
    def test_users_own_labels_and_waiting_states_are_called(self):
        for status in ("", None, "pending", "queue", "queued", "no-answer", "no answer",
                       "Warm Lead", "Cold Lead", "Hot Lead", "New", "  warm lead  "):
            self.assertTrue(is_callable_row_status(status), status)

    def test_rows_the_app_already_handled_are_skipped(self):
        for status in ("calling", "ongoing", "in-progress", "ringing", "completed",
                       "Completed", "failed", "busy", "cancelled", "do_not_call"):
            self.assertFalse(is_callable_row_status(status), status)

    def test_both_sheet_readers_use_the_same_rule(self):
        call_src = Path("app/api/call.py").read_text(encoding="utf-8")
        tel_src = Path("app/services/telephony_service.py").read_text(encoding="utf-8")
        self.assertIn('telephony_service.is_callable_row_status(row.get("status"))', call_src)
        self.assertNotIn("triggerable_statuses", call_src)
        self.assertIn("if not is_callable_row_status(status):", tel_src)


if __name__ == "__main__":
    unittest.main()
