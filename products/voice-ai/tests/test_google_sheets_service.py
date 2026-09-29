"""Tests for Google Sheets service-account credential provisioning.

Bulk-campaign write-back (update_sheet_feedback) previously only worked on
whichever machine happened to have a literal credentials.json file on disk
(see TECHNICAL_DEBT.md). These tests cover the env-var-based provisioning
path added to fix that -- GOOGLE_SHEETS_CREDENTIALS_JSON, checked before
falling back to the file-based lookup, so any environment can provision
this without a mounted file.
"""

import json
import os
import unittest
from unittest.mock import MagicMock, patch

from app.services import google_sheets_service as sheets

SAMPLE_KEY = {
    "type": "service_account",
    "project_id": "digidara-test",
    "private_key_id": "abc123",
    "private_key": "-----BEGIN PRIVATE KEY-----\nfake\n-----END PRIVATE KEY-----\n",
    "client_email": "voice-ai-sheets@digidara-test.iam.gserviceaccount.com",
    "client_id": "1",
    "token_uri": "https://oauth2.googleapis.com/token",
}

SCOPE = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]


class LoadServiceAccountCredentialsTests(unittest.TestCase):
    def test_prefers_env_var_json_over_a_credentials_file(self):
        with patch.dict(os.environ, {"GOOGLE_SHEETS_CREDENTIALS_JSON": json.dumps(SAMPLE_KEY)}):
            with patch.object(
                sheets.Credentials, "from_service_account_info", return_value=MagicMock()
            ) as from_info, patch.object(
                sheets.Credentials, "from_service_account_file"
            ) as from_file:
                sheets.load_service_account_credentials(SCOPE)
        from_info.assert_called_once_with(SAMPLE_KEY, scopes=SCOPE)
        from_file.assert_not_called()

    def test_rejects_malformed_env_var_json(self):
        with patch.dict(os.environ, {"GOOGLE_SHEETS_CREDENTIALS_JSON": "{not valid json"}):
            with self.assertRaises(sheets.GoogleSheetsCredentialsError):
                sheets.load_service_account_credentials(SCOPE)

    def test_falls_back_to_credentials_file_when_env_var_is_unset(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(sheets, "find_credentials_file", return_value="/fake/credentials.json"):
                with patch("os.path.exists", return_value=True):
                    with patch.object(
                        sheets.Credentials, "from_service_account_file", return_value=MagicMock()
                    ) as from_file:
                        sheets.load_service_account_credentials(SCOPE)
        from_file.assert_called_once_with("/fake/credentials.json", scopes=SCOPE)

    def test_raises_a_clear_error_when_nothing_is_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(sheets, "find_credentials_file", return_value="/fake/credentials.json"):
                with patch("os.path.exists", return_value=False):
                    with self.assertRaises(sheets.GoogleSheetsCredentialsError) as ctx:
                        sheets.load_service_account_credentials(SCOPE)
        self.assertIn("GOOGLE_SHEETS_CREDENTIALS_JSON", str(ctx.exception))


class UpdateSheetFeedbackCredentialErrorTests(unittest.TestCase):
    def test_missing_credentials_is_swallowed_like_every_other_failure(self):
        """update_sheet_feedback already treats a network error, a quota
        error, or a missing sheet as non-fatal (logs and returns) -- a
        missing/misconfigured credential must behave the same way, not be a
        special case that raises past every caller (both real call sites
        already wrap this in their own try/except regardless, but the
        function's own contract should be consistent)."""
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(sheets, "find_credentials_file", return_value="/fake/credentials.json"):
                with patch("os.path.exists", return_value=False):
                    with patch.object(sheets, "_record_tenant_sheet_usage"):
                        sheets.update_sheet_feedback(
                            "https://docs.google.com/spreadsheets/d/abc123/edit", 2,
                            {"status": "completed"}, tenant_id=7,
                        )  # must not raise


if __name__ == "__main__":
    unittest.main()
