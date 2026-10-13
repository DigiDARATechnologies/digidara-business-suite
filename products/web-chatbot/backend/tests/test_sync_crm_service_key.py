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
from sqlalchemy import create_engine
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


from auth import AuthenticatedUser
from database import Base
from models import Tenant
from routers.leads import SyncTriggerRequest, sync_crm_now

API_KEY = "test-only-sync-trigger-key-000000000000"


class SyncCrmNowUserSessionTests(unittest.TestCase):
    def test_user_session_cannot_trigger_delivery_outside_crm(self):
        db = MagicMock()
        with patch("routers.leads.current_user") as user, patch("routers.leads.sync_tenant") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(authorization="Bearer user-jwt",x_sync_api_key=None,db=db)
        self.assertEqual(ctx.exception.status_code,401)
        mocked.assert_not_called()
        user.assert_not_called()

    def test_missing_bearer_token_is_rejected(self):
        db = MagicMock()
        with patch("routers.leads.deliver_pending") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(authorization=None, x_sync_api_key=None, db=db)
        self.assertEqual(401, ctx.exception.status_code)
        mocked.assert_not_called()



class SelectionSummaryAuthTests(unittest.TestCase):
    @patch.dict(os.environ,{"CRM_SYNC_TRIGGER_API_KEY":API_KEY})
    def test_summary_requires_service_key_and_is_read_only(self):
        from routers.leads import sync_crm_summary
        db=MagicMock()
        with patch("crm_outbox_service.channel_summary",return_value={"hot":2,"not_chatted":1}) as summary:
            with self.assertRaises(HTTPException) as missing:
                sync_crm_summary("tenant-99","instagram",None,db)
            self.assertEqual(missing.exception.status_code,401)
            summary.assert_not_called()
            result=sync_crm_summary("tenant-99","instagram",API_KEY,db)
            self.assertEqual(result,{"hot":2,"not_chatted":1})
            summary.assert_called_once_with(db,"tenant-99","instagram")
        db.commit.assert_not_called()

    @patch.dict(os.environ,{"CRM_SYNC_TRIGGER_API_KEY":API_KEY})
    def test_selection_conflict_returns_409(self):
        from crm_sync_job_service import ActiveSelectionConflict
        db=MagicMock()
        with patch("crm_sync_job_service.start_job",side_effect=ActiveSelectionConflict("different selection")):
            with self.assertRaises(HTTPException) as error:
                sync_crm_now(body=SyncTriggerRequest(tenant_id="tenant-99",channel="instagram",tiers=["hot"],background=True),x_sync_api_key=API_KEY,db=db)
        self.assertEqual(error.exception.status_code,409)

class SyncCrmNowServiceKeyTests(unittest.TestCase):
    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_valid_service_key_delivers_the_explicitly_named_tenant(self):
        db = MagicMock()
        with patch("routers.leads.sync_tenant", return_value={"delivered":4}) as mocked:
            result = sync_crm_now(
                body=SyncTriggerRequest(tenant_id="tenant-99"),
                x_sync_api_key=API_KEY,
                db=db,
            )
        mocked.assert_called_once_with(db, "tenant-99")
        self.assertEqual({"delivered": 4}, result)


    @patch.dict(os.environ,{"CRM_SYNC_TRIGGER_API_KEY":API_KEY})
    def test_background_sync_forwards_selected_channel(self):
        db=MagicMock()
        with patch("crm_sync_job_service.start_job",return_value={"job_id":"job","channel":"messenger","status":"queued"}) as start:
            result=sync_crm_now(body=SyncTriggerRequest(tenant_id="tenant-99",channel="messenger",background=True),x_sync_api_key=API_KEY,db=db)
        start.assert_called_once_with(db,"tenant-99",channel="messenger")
        self.assertEqual(result["channel"],"messenger")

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


class SyncCrmNowServiceKeyNonexistentTenantTests(unittest.TestCase):
    """The service key only proves the caller is CRM -- it says nothing
    about which tenant to sync, so a supplied tenant_id that doesn't
    correspond to a real tenant must be rejected before any data is
    touched, not silently scope a query to zero rows."""

    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.real_tenant = Tenant(name="Real Tenant")
        self.db.add(self.real_tenant)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_nonexistent_tenant_id_is_rejected(self):
        with patch("routers.leads.deliver_pending") as mocked:
            with self.assertRaises(HTTPException) as ctx:
                sync_crm_now(
                    body=SyncTriggerRequest(tenant_id="does-not-exist"),
                    x_sync_api_key=API_KEY,
                    db=self.db,
                )
        self.assertEqual(404, ctx.exception.status_code)
        mocked.assert_not_called()

    @patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": API_KEY})
    def test_real_tenant_id_is_accepted(self):
        with patch("routers.leads.sync_tenant", return_value={"delivered":0}) as mocked:
            result = sync_crm_now(
                body=SyncTriggerRequest(tenant_id=self.real_tenant.id),
                x_sync_api_key=API_KEY,
                db=self.db,
            )
        mocked.assert_called_once_with(self.db, self.real_tenant.id)
        self.assertEqual({"delivered": 0}, result)


if __name__ == "__main__":
    unittest.main()
