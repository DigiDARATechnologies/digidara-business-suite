import os
import unittest
from unittest.mock import MagicMock, patch
from pathlib import Path

from cryptography.fernet import Fernet

from app.services import calendar_service


class CalendarServiceTests(unittest.TestCase):
    def test_scopes_cover_calendar_list_freebusy_and_event_creation(self):
        self.assertIn("https://www.googleapis.com/auth/calendar.calendarlist.readonly", calendar_service.SCOPES)
        self.assertIn("https://www.googleapis.com/auth/calendar.events.freebusy", calendar_service.SCOPES)
        self.assertIn("https://www.googleapis.com/auth/calendar.events", calendar_service.SCOPES)

    def test_freebusy_calendar_error_is_not_reported_as_available(self):
        db = MagicMock()
        stored = {"refresh_token": "secret", "access_token": "token", "access_token_expires_at": "2999-01-01T00:00:00+00:00", "calendar_id": "calendar", "timezone": "UTC", "status": "connected"}
        response = MagicMock(status_code=200)
        response.json.return_value = {"calendars": {"calendar": {"errors": [{"reason": "notFound"}]}}}
        # BUG-009: this test used to pass only on machines that happened to have
        # DATA_ENCRYPTION_KEY set (CI and fresh checkouts raised
        # CredentialEncryptionError instead), so it supplies its own key.
        with patch.dict(os.environ, {"DATA_ENCRYPTION_KEY": Fernet.generate_key().decode()}), \
             patch("app.services.calendar_service.credentials.resolve_google_calendar_credentials", return_value=stored), \
             patch("app.services.calendar_service.requests.post", return_value=response):
            with self.assertRaises(calendar_service.CalendarError):
                calendar_service.check_availability(db, 7, "2026-10-01T10:00:00+00:00", "2026-10-01T10:30:00+00:00")

    def test_confirmation_contract_uses_opaque_proposal_and_locked_row(self):
        source = Path(calendar_service.__file__).read_text(encoding="utf-8")
        self.assertIn("proposal_id", source)
        self.assertIn("confirmation_expires_at", source)
        self.assertIn("proposal_id=%s FOR UPDATE", source)
        self.assertIn("_provider_event_id", source)

    def test_schema_and_startup_create_credential_prerequisite(self):
        root = Path(calendar_service.__file__).parents[2]
        self.assertIn("CREATE TABLE IF NOT EXISTS api_credentials", (root / "app" / "database" / "db.py").read_text(encoding="utf-8"))
        self.assertIn("CREATE TABLE IF NOT EXISTS api_credentials", (root / "schema.sql").read_text(encoding="utf-8"))

    def test_connection_status_does_not_expose_tokens(self):
        db = MagicMock()
        with patch("app.services.calendar_service.credentials.get_credential", return_value={
            "refresh_token": "secret", "access_token": "also-secret", "calendar_id": "calendar@example.com",
            "timezone": "Asia/Kolkata", "status": "connected",
        }):
            result = calendar_service.connection_status(db, 7)
        self.assertTrue(result["connected"])
        self.assertNotIn("refresh_token", result)
        self.assertNotIn("access_token", result)

    def test_refresh_failure_marks_connection_for_reauthorization(self):
        db = MagicMock()
        stored = {"refresh_token": "secret", "access_token": "", "access_token_expires_at": "", "calendar_id": "a", "timezone": "UTC", "status": "connected"}
        response = MagicMock(status_code=400)
        with patch("app.services.calendar_service.credentials.resolve_google_calendar_credentials", return_value=stored), \
             patch("app.services.calendar_service._oauth_config", return_value=("id", "secret", "https://example.test/callback")), \
             patch("app.services.calendar_service.requests.post", return_value=response), \
             patch("app.services.calendar_service._store") as save:
            with self.assertRaises(calendar_service.CalendarError) as raised:
                calendar_service._access_token(db, 7)
        self.assertEqual("authentication_failure", raised.exception.category)
        self.assertEqual("reauthorization_required", save.call_args.args[2]["status"])

    def test_old_scope_connection_requires_reauthorization(self):
        db = MagicMock()
        stored = {"refresh_token": "secret", "access_token": "token", "access_token_expires_at": "2999-01-01T00:00:00+00:00", "calendar_id": "a", "timezone": "UTC", "status": "connected", "scopes": "https://www.googleapis.com/auth/calendar.events"}
        with patch("app.services.calendar_service.credentials.resolve_google_calendar_credentials", return_value=stored), \
             patch("app.services.calendar_service._store") as save:
            with self.assertRaises(calendar_service.CalendarError) as raised:
                calendar_service._access_token(db, 7)
        self.assertEqual("authentication_failure", raised.exception.category)
        self.assertEqual("scope_reauthorization_required", save.call_args.args[2]["failure_reason"])


if __name__ == "__main__":
    unittest.main()
