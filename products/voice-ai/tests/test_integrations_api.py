"""Tests for the manual CRM-sync trigger (POST /integrations/crm/sync).

Calls the route function directly (not through a full FastAPI TestClient)
to avoid importing app.main's full dependency chain, matching the style
already used for admin-route tests in test_tenant_isolation.py.
"""
import os
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api.integrations import SyncTriggerRequest, sync_crm_now

API_KEY = "test-only-sync-trigger-key-000000000000"


class SyncCrmNowIsCrmOnlyTests(unittest.TestCase):
    """Leads move only when CRM's "Sync Voice AI" button calls in with the
    service key -- a logged-in Voice AI admin session is not a trigger."""

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_admin_session_without_service_key_is_rejected(self):
        db = MagicMock()
        with patch("app.services.crm_outbox_service.sync_tenant") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(body=SyncTriggerRequest(tenant_id=42), x_sync_api_key=None, db=db)
        self.assertEqual(401, ctx.exception.status_code)
        mocked.assert_not_called()


class SyncCrmNowServiceKeyTests(unittest.TestCase):
    """The new path: CRM's own "Sync Voice AI Leads" button, authenticated
    with a shared service key instead of an admin session."""

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_valid_service_key_delivers_the_explicitly_named_tenant(self):
        db = MagicMock()
        with patch("app.services.crm_outbox_service.sync_tenant", return_value={"delivered": 5, "remaining": 0}) as mocked:
            result = sync_crm_now(
                body=SyncTriggerRequest(tenant_id=99),
                x_sync_api_key=API_KEY,
                db=db,
            )
        mocked.assert_called_once_with(db, 99, tiers=None)
        self.assertEqual({"delivered": 5, "remaining": 0}, result)

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_service_key_without_a_tenant_id_is_rejected(self):
        db = MagicMock()
        with patch("app.services.crm_outbox_service.sync_tenant") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(body=None, x_sync_api_key=API_KEY, db=db)
        self.assertEqual(422, ctx.exception.status_code)
        mocked.assert_not_called()

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_wrong_service_key_is_rejected(self):
        db = MagicMock()
        with patch("app.services.crm_outbox_service.sync_tenant") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(body=SyncTriggerRequest(tenant_id=99), x_sync_api_key="a-completely-wrong-key", db=db)
        self.assertEqual(401, ctx.exception.status_code)
        mocked.assert_not_called()

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": ""})
    def test_sync_is_disabled_when_the_service_key_is_not_configured(self):
        """An empty configured key must never match an empty or missing header."""
        db = MagicMock()
        with patch("app.services.crm_outbox_service.sync_tenant") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(body=SyncTriggerRequest(tenant_id=99), x_sync_api_key="", db=db)
        self.assertEqual(401, ctx.exception.status_code)
        mocked.assert_not_called()

if __name__ == "__main__":
    unittest.main()
