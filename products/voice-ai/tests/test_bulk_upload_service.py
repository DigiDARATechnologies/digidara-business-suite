"""Tests for Excel/CSV upload parsing and the upload-batch queue adapter."""

import io
import unittest
from unittest.mock import MagicMock, patch

from app.services import bulk_upload_service


class IsUploadReferenceTests(unittest.TestCase):
    def test_recognizes_upload_prefixed_reference(self):
        self.assertTrue(bulk_upload_service.is_upload_reference("upload:abc-123"))

    def test_real_sheet_url_is_not_an_upload_reference(self):
        self.assertFalse(
            bulk_upload_service.is_upload_reference("https://docs.google.com/spreadsheets/d/xyz")
        )

    def test_blank_or_none_is_not_an_upload_reference(self):
        self.assertFalse(bulk_upload_service.is_upload_reference(""))
        self.assertFalse(bulk_upload_service.is_upload_reference(None))


class ParseFileTests(unittest.TestCase):
    def test_parses_csv_with_phone_no_header_variant(self):
        content = "Name,Phone no,Course\nRanjeeth,9994146080,AI Course\n".encode()
        rows = bulk_upload_service.parse_file("leads.csv", content)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Ranjeeth")
        self.assertEqual(rows[0]["phone"], "9994146080")
        self.assertEqual(rows[0]["investigated_course"], "AI Course")
        self.assertEqual(rows[0]["row_number"], 2)

    def test_parses_xlsx(self):
        from openpyxl import Workbook

        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Name", "Phone", "Language"])
        sheet.append(["Hema", "6380353710", "tamil"])
        buffer = io.BytesIO()
        workbook.save(buffer)

        rows = bulk_upload_service.parse_file("leads.xlsx", buffer.getvalue())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["phone"], "6380353710")
        self.assertEqual(rows[0]["language"], "tamil")

    def test_xlsx_numeric_phone_column_does_not_get_a_trailing_decimal(self):
        """Regression test for a real bulk-calling failure: Excel stores a
        phone-number column as numeric unless the user explicitly formats it
        as Text, so openpyxl hands back a Python float for a cell like
        8438875547 rather than a string (confirmed directly in a real
        bulk_upload_rows record: phone stored as "8438875547.0"). A naive
        str(cell) then produces that trailing ".0", and normalize_phone()
        strips only the "." (not the trailing "0"), silently mangling it into
        a different, wrong 11-digit number -- confirmed to have caused at
        least one real dial failure in that same batch.

        openpyxl's own Workbook().save()/load_workbook() round-trip
        normalizes a whole-number float back to an int on read, so it cannot
        reproduce the exact float-typed cell a real Excel-exported .xlsx file
        produces -- this tests the actual unit responsible, _cell_to_str,
        directly with the real float value observed in production."""
        self.assertEqual(bulk_upload_service._cell_to_str(8438875547.0), "8438875547")
        self.assertEqual(bulk_upload_service._cell_to_str(9159075022.0), "9159075022")
        # Non-integer floats and plain strings must still pass through untouched.
        self.assertEqual(bulk_upload_service._cell_to_str(3.5), "3.5")
        self.assertEqual(bulk_upload_service._cell_to_str("  9994146080  "), "9994146080")
        self.assertEqual(bulk_upload_service._cell_to_str(None), "")

    def test_rejects_unsupported_extension(self):
        with self.assertRaises(ValueError):
            bulk_upload_service.parse_file("leads.pdf", b"not a real file")

    def test_empty_file_returns_no_rows(self):
        self.assertEqual(bulk_upload_service.parse_file("leads.csv", b""), [])

    def test_rows_without_a_phone_number_are_still_parsed_but_flaggable(self):
        content = "Name,Phone,Course\nNo Phone Person,,AI Course\n".encode()
        rows = bulk_upload_service.parse_file("leads.csv", content)
        self.assertEqual(rows[0]["phone"], "")


class CreateBatchTests(unittest.TestCase):
    def test_skips_rows_with_no_phone_and_returns_upload_reference(self):
        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor
        rows = [
            {"row_number": 2, "name": "A", "phone": "9000000001"},
            {"row_number": 3, "name": "B", "phone": ""},
        ]
        reference = bulk_upload_service.create_batch(conn, 1, 5, "leads.csv", rows)
        self.assertTrue(reference.startswith(bulk_upload_service.UPLOAD_PREFIX))
        self.assertEqual(cursor.execute.call_count, 1)
        conn.commit.assert_called_once()


class ReadAndUpdateRowsTests(unittest.TestCase):
    def test_read_rows_shapes_output_like_sheet_rows(self):
        fake_db = MagicMock()
        fake_cursor = MagicMock()
        fake_db.cursor.return_value = fake_cursor
        fake_cursor.fetchall.return_value = [
            {"row_index": 2, "name": "A", "phone": "9000000001", "language": "english",
             "status": "queue", "investigated_course": "", "internship_or_course": "", "course_duration": ""}
        ]
        with patch("app.database.db.get_db_connection", return_value=fake_db):
            rows = bulk_upload_service.read_rows("upload:test-id", tenant_id=7)
        self.assertEqual(rows[0]["row_number"], 2)
        self.assertEqual(rows[0]["status"], "queue")
        fake_db.close.assert_called_once()

    def test_update_status_scopes_to_upload_id_and_row(self):
        fake_db = MagicMock()
        fake_cursor = MagicMock()
        fake_db.cursor.return_value = fake_cursor
        with patch("app.database.db.get_db_connection", return_value=fake_db):
            bulk_upload_service.update_status("upload:test-id", 2, "ongoing", tenant_id=7)
        sql, args = fake_cursor.execute.call_args[0]
        self.assertEqual(args[:4], ("ongoing", "test-id", 2, 7))
        # Dialler-written statuses must never overwrite a row the operator stopped.
        self.assertIn("NOT IN", sql)
        self.assertEqual(args[4:], ("cancelled", "canceled"))
        fake_db.commit.assert_called_once()

    def test_update_feedback_only_writes_when_status_present(self):
        with patch.object(bulk_upload_service, "update_status") as update_mock:
            bulk_upload_service.update_feedback("upload:test-id", 2, {"summary": "no status here"}, tenant_id=7)
        update_mock.assert_not_called()

        with patch.object(bulk_upload_service, "update_status") as update_mock:
            bulk_upload_service.update_feedback("upload:test-id", 2, {"status": "completed"}, tenant_id=7)
        update_mock.assert_called_once_with("upload:test-id", 2, "completed", tenant_id=7)


class BuildResultsWorkbookTests(unittest.TestCase):
    """User-requested feature: Google Sheets already lets the operator
    re-open the live sheet to see updated call results; an uploaded file has
    no equivalent, so this generates a downloadable .xlsx with the same
    depth (status, duration, summary, lead score, qualification)."""

    def test_joins_on_sheet_url_and_row_not_customer_or_campaign(self):
        """A customer can accumulate multiple call_logs rows across retries
        for the same campaign -- joining on (sheet_url, sheet_row) instead
        avoids that ambiguity, since sheet_row is unique per uploaded row."""
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchall.return_value = []

        bulk_upload_service.build_results_workbook(db, "upload:test-id", tenant_id=7)

        executed_sql, params = cursor.execute.call_args.args
        self.assertIn("cl.sheet_url = %s AND cl.sheet_row = bur.row_index", executed_sql)
        self.assertIn("WHERE bur.upload_id = %s AND bur.tenant_id = %s", executed_sql)
        self.assertEqual(("upload:test-id", "test-id", 7), params)

    def test_workbook_contains_original_data_and_call_outcome_columns(self):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchall.return_value = [
            {
                "row_index": 2, "name": "Ranjeeth", "phone": "9994146080", "language": "tamil",
                "investigated_course": "AI Course", "internship_or_course": None, "course_duration": None,
                "call_status": "completed", "duration": 180, "summary": "Interested in AI course",
                "lead_score": 85, "qualification": "hot", "lead_status": "interested",
                "followup_date": None, "joining_date": None,
            },
        ]

        workbook_bytes = bulk_upload_service.build_results_workbook(db, "upload:test-id", tenant_id=7)

        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(workbook_bytes))
        sheet = workbook.active
        header = [cell.value for cell in sheet[1]]
        data_row = [cell.value for cell in sheet[2]]
        self.assertEqual(list(bulk_upload_service._RESULT_HEADERS), header)
        self.assertIn("Ranjeeth", data_row)
        self.assertIn("completed", data_row)
        self.assertIn(85, data_row)
        self.assertIn("hot", data_row)

    def test_a_row_with_no_matching_call_log_still_appears(self):
        """A LEFT JOIN, not an INNER JOIN -- a row that was uploaded but
        never actually got called (e.g. still queued) must still appear in
        the export, just with blank outcome columns, rather than being
        silently dropped."""
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchall.return_value = [
            {
                "row_index": 2, "name": "Queued Person", "phone": "9000000001", "language": "english",
                "investigated_course": None, "internship_or_course": None, "course_duration": None,
                "call_status": None, "duration": None, "summary": None,
                "lead_score": None, "qualification": None, "lead_status": None,
                "followup_date": None, "joining_date": None,
            },
        ]

        workbook_bytes = bulk_upload_service.build_results_workbook(db, "upload:test-id", tenant_id=7)

        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(workbook_bytes))
        sheet = workbook.active
        data_row = [cell.value for cell in sheet[2]]
        self.assertIn("Queued Person", data_row)


if __name__ == "__main__":
    unittest.main()
