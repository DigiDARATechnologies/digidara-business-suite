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


class SyncCrmNowAdminSessionTests(unittest.TestCase):
    """The existing path: a logged-in Voice AI admin, from Voice AI's own
    dashboard -- unaffected by adding the service-key path alongside it."""

    def test_calls_deliver_pending_scoped_to_the_calling_admins_tenant(self):
        db = MagicMock()
        with patch("app.api.integrations.current_admin", return_value={"tenant_id": 42}), \
             patch("app.services.crm_outbox_service.deliver_pending", return_value=3) as mocked:
            result = sync_crm_now(authorization="Bearer a-real-admin-jwt", x_sync_api_key=None, db=db)

        mocked.assert_called_once_with(db, tenant_id=42)
        self.assertEqual({"delivered": 3}, result)

    def test_a_different_admins_tenant_id_is_what_gets_scoped(self):
        db = MagicMock()
        with patch("app.api.integrations.current_admin", return_value={"tenant_id": 7}), \
             patch("app.services.crm_outbox_service.deliver_pending", return_value=0) as mocked:
            sync_crm_now(authorization="Bearer another-admin-jwt", x_sync_api_key=None, db=db)
        mocked.assert_called_once_with(db, tenant_id=7)


class SyncCrmNowServiceKeyTests(unittest.TestCase):
    """The new path: CRM's own "Sync Voice AI Leads" button, authenticated
    with a shared service key instead of an admin session."""

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_valid_service_key_delivers_the_explicitly_named_tenant(self):
        db = MagicMock()
        with patch("app.services.crm_outbox_service.deliver_pending", return_value=5) as mocked:
            result = sync_crm_now(
                body=SyncTriggerRequest(tenant_id=99),
                x_sync_api_key=API_KEY,
                db=db,
            )
        mocked.assert_called_once_with(db, tenant_id=99)
        self.assertEqual({"delivered": 5}, result)

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_service_key_without_a_tenant_id_is_rejected(self):
        db = MagicMock()
        with patch("app.services.crm_outbox_service.deliver_pending") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(body=None, x_sync_api_key=API_KEY, db=db)
        self.assertEqual(422, ctx.exception.status_code)
        mocked.assert_not_called()

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_wrong_service_key_falls_through_to_admin_auth_and_is_rejected(self):
        db = MagicMock()
        with patch("app.api.integrations.current_admin", side_effect=HTTPException(401, "no token")):
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(
                    body=SyncTriggerRequest(tenant_id=99),
                    x_sync_api_key="a-completely-wrong-key",
                    authorization=None,
                    db=db,
                )
        self.assertEqual(401, ctx.exception.status_code)

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": ""})
    def test_service_key_path_is_disabled_when_not_configured(self):
        """An empty configured key must never accidentally match an empty
        or missing header -- falls through to requiring a real admin."""
        db = MagicMock()
        with patch("app.api.integrations.current_admin", side_effect=HTTPException(401, "no token")):
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(body=SyncTriggerRequest(tenant_id=99), x_sync_api_key="", authorization=None, db=db)
        self.assertEqual(401, ctx.exception.status_code)


if __name__ == "__main__":
    unittest.main()
