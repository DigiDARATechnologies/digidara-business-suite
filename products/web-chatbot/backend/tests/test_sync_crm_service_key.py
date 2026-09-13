"""Tests for POST /api/leads/sync-crm's two auth paths: a signed-in
dashboard user (existing), and CRM's own service key (new -- the "Sync
Chatbot Leads" button living in CRM's own UI instead)."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException

from auth import AuthenticatedUser
from routers.leads import SyncTriggerRequest, sync_crm_now

API_KEY = "test-only-sync-trigger-key-000000000000"


class SyncCrmNowUserSessionTests(unittest.TestCase):
    def test_valid_bearer_token_delivers_that_users_own_tenant(self):
        db = MagicMock()
        fake_user = AuthenticatedUser(user_id="u1", tenant_id="tenant-42", email="a@example.com", role="owner")
        with patch("routers.leads.current_user", return_value=fake_user), \
             patch("routers.leads.deliver_pending", return_value=2) as mocked:
            result = sync_crm_now(authorization="Bearer a-real-user-jwt", x_sync_api_key=None, db=db)

        mocked.assert_called_once_with(db, tenant_id="tenant-42")
        self.assertEqual({"delivered": 2}, result)

    def test_missing_bearer_token_is_rejected(self):
        db = MagicMock()
        with patch("routers.leads.deliver_pending") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(authorization=None, x_sync_api_key=None, db=db)
        self.assertEqual(401, ctx.exception.status_code)
        mocked.assert_not_called()


class SyncCrmNowServiceKeyTests(unittest.TestCase):
    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_valid_service_key_delivers_the_explicitly_named_tenant(self):
        db = MagicMock()
        with patch("routers.leads.deliver_pending", return_value=4) as mocked:
            result = sync_crm_now(
                body=SyncTriggerRequest(tenant_id="tenant-99"),
                x_sync_api_key=API_KEY,
                db=db,
            )
        mocked.assert_called_once_with(db, tenant_id="tenant-99")
        self.assertEqual({"delivered": 4}, result)

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_service_key_without_a_tenant_id_is_rejected(self):
        db = MagicMock()
        with patch("routers.leads.deliver_pending") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(body=None, x_sync_api_key=API_KEY, db=db)
        self.assertEqual(422, ctx.exception.status_code)
        mocked.assert_not_called()

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_wrong_service_key_falls_through_to_requiring_a_real_bearer_token(self):
        db = MagicMock()
        with patch("routers.leads.deliver_pending") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(
                    body=SyncTriggerRequest(tenant_id="tenant-99"),
                    x_sync_api_key="a-completely-wrong-key",
                    authorization=None,
                    db=db,
                )
        self.assertEqual(401, ctx.exception.status_code)
        mocked.assert_not_called()

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": ""})
    def test_service_key_path_is_disabled_when_not_configured(self):
        """An empty configured key must never accidentally match an empty
        or missing header -- falls through to requiring a real bearer token."""
        db = MagicMock()
        with patch("routers.leads.deliver_pending") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(body=SyncTriggerRequest(tenant_id="tenant-99"), x_sync_api_key="", authorization=None, db=db)
        self.assertEqual(401, ctx.exception.status_code)
        mocked.assert_not_called()


if __name__ == "__main__":
    unittest.main()
