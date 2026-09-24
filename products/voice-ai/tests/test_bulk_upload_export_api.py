"""Tests for GET /calls/bulk-upload-export -- lets an operator download an
uploaded batch's original data plus its call outcomes, the file-upload
equivalent of just re-opening a live Google Sheet to see the same thing."""

import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api.call import bulk_upload_export


class BulkUploadExportApiTests(unittest.TestCase):
    def test_rejects_a_real_google_sheet_url_with_a_clear_message(self):
        db = MagicMock()
        with self.assertRaises(HTTPException) as raised:
            bulk_upload_export("https://docs.google.com/spreadsheets/d/xyz", user={"tenant_id": 7}, db=db)
        self.assertEqual(400, raised.exception.status_code)
        self.assertIn("Google Sheet directly", raised.exception.detail)

    def test_returns_an_xlsx_attachment_for_a_real_upload_reference(self):
        db = MagicMock()
        with patch("app.api.call.bulk_upload_service.upload_exists", return_value=True), patch(
            "app.api.call.bulk_upload_service.build_results_workbook",
            return_value=b"fake-xlsx-bytes",
        ) as build:
            response = bulk_upload_export("upload:test-id", user={"tenant_id": 7}, db=db)
        build.assert_called_once_with(db, "upload:test-id", tenant_id=7)
        self.assertEqual(b"fake-xlsx-bytes", response.body)
        self.assertEqual(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            response.media_type,
        )
        self.assertIn("call-results-test-id.xlsx", response.headers["content-disposition"])


if __name__ == "__main__":
    unittest.main()
