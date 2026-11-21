"""BUG-005 (Voice AI Bugs, Low): the Integrations page always reported Google Sheets as 'not configured'.

/system/integrations tested an env var (GOOGLE_SERVICE_ACCOUNT_JSON) that nothing
else in the app reads; Sheets access actually comes from GOOGLE_SHEETS_CREDENTIALS_JSON
or a credentials.json file. The status now asks the same code that loads the credentials.
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.api.insights import integrations
from app.services import google_sheets_service as sheets

SHEETS_ENV = ("GOOGLE_SHEETS_CREDENTIALS_JSON", "GOOGLE_APPLICATION_CREDENTIALS", "GOOGLE_SERVICE_ACCOUNT_JSON")


def _status(payload, name):
    return next(item["status"] for item in payload if item["name"] == name)


class GoogleSheetsStatusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        clean = {name: "" for name in SHEETS_ENV}
        env = patch.dict(os.environ, clean)
        env.start()
        self.addCleanup(env.stop)
        # no credentials.json anywhere the default lookup would search
        missing = patch.object(sheets, "find_credentials_file", return_value=str(Path(self.tmp.name) / "credentials.json"))
        missing.start()
        self.addCleanup(missing.stop)

    def test_not_configured_when_there_is_no_service_account(self):
        self.assertFalse(sheets.is_configured())
        self.assertEqual("not_configured", _status(integrations(), "Google Sheets"))

    def test_configured_through_the_env_json_the_app_actually_uses(self):
        with patch.dict(os.environ, {"GOOGLE_SHEETS_CREDENTIALS_JSON": '{"type": "service_account"}'}):
            self.assertTrue(sheets.is_configured())
            self.assertEqual("configured", _status(integrations(), "Google Sheets"))

    def test_configured_through_a_credentials_file(self):
        Path(self.tmp.name, "credentials.json").write_text("{}", encoding="utf-8")
        self.assertTrue(sheets.is_configured())
        self.assertEqual("configured", _status(integrations(), "Google Sheets"))

    def test_blank_env_value_and_a_missing_file_do_not_count(self):
        with patch.dict(os.environ, {"GOOGLE_SHEETS_CREDENTIALS_JSON": "   "}):
            self.assertFalse(sheets.is_configured())

    def test_the_old_env_var_nothing_reads_no_longer_drives_the_status(self):
        with patch.dict(os.environ, {"GOOGLE_SERVICE_ACCOUNT_JSON": '{"type": "service_account"}'}):
            self.assertEqual("not_configured", _status(integrations(), "Google Sheets"))

    def test_status_agrees_with_what_the_credential_loader_would_do(self):
        """The whole point: 'configured' must mean load_service_account_credentials() has a source."""
        with patch.dict(os.environ, {"GOOGLE_SHEETS_CREDENTIALS_JSON": "not-json"}):
            self.assertTrue(sheets.is_configured(), "a source exists (even if malformed) -- the loader reports the parse error")
        self.assertFalse(sheets.is_configured())
        with self.assertRaises(sheets.GoogleSheetsCredentialsError):
            sheets.load_service_account_credentials(["scope"])

    def test_the_other_integrations_are_unchanged(self):
        with patch.dict(os.environ, {"PLIVO_AUTH_ID": "x", "OPENAI_API_KEY": "", "ELEVENLABS_API_KEY": "k"}),              patch("app.services.gemini_engine.gemini_text_key", return_value=""):
            payload = integrations()
        self.assertEqual("configured", _status(payload, "Plivo"))
        self.assertEqual("not_configured", _status(payload, "Gemini"))
        self.assertEqual("configured", _status(payload, "ElevenLabs (legacy)"))
        self.assertEqual(4, len(payload))


if __name__ == "__main__":
    unittest.main()
