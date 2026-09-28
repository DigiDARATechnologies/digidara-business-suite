"""Tests for CRM's own "Sync Voice AI Leads" / "Sync Chatbot Leads"
buttons: POST /api/integrations/sync/voice-ai and
POST /api/integrations/sync/chatbot.

CRM calls OUT to that product's own manual-sync endpoint using a shared
service key (see products/voice-ai/app/api/integrations.py and
products/web-chatbot/backend/routers/leads.py for the receiving side).
These tests mock the outbound requests.post call -- no real network.
"""
import os
import unittest
from unittest.mock import MagicMock, patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-crm-sync-trigger-secret"
os.environ["JWT_SECRET_KEY"] = "test-crm-sync-trigger-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Lead, Tenant, User


class CrmSyncTriggerTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            GROQ_API_KEY="",
            VOICE_AI_SYNC_URL="https://voice-ai.example.com/integrations/crm/sync",
            VOICE_AI_SYNC_API_KEY="voice-sync-key",
            VOICE_AI_SYNC_TENANT_ID="7",
            CHATBOT_SYNC_URL="https://chatbot.example.com/api/leads/sync-crm",
            CHATBOT_SYNC_API_KEY="chatbot-sync-key",
            CHATBOT_SYNC_TENANT_ID="tenant-abc",
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()

        self.admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin.set_password("Password@123")
        db.session.add(self.admin)
        db.session.commit()

        self.admin_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def _mock_response(self, json_body, status_code=200):
        response = MagicMock()
        response.json.return_value = json_body
        response.status_code = status_code
        response.raise_for_status.return_value = None
        return response

    @patch("routes.external_sources.website_db_connection")
    def test_shared_website_database_cannot_sync_into_an_unconfigured_tenant(self, website_connection):
        second_tenant = Tenant(id=2, name="Second Tenant", slug="second-tenant", status="active")
        second_admin = User(name="Second Admin", email="second@example.com", role="admin", is_active=1, tenant_id=2)
        second_admin.set_password("Password@123")
        db.session.add_all([second_tenant, second_admin])
        db.session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(second_admin.id))}"}

        response = self.client.post("/api/external-sources/sync-website-leads", headers=headers)

        self.assertEqual(response.status_code, 403)
        self.assertIn("not configured for this workspace", response.get_json()["message"])
        website_connection.assert_not_called()

    @patch("routes.integrations.requests.post")
    def test_sync_voice_ai_calls_the_configured_url_with_the_service_key_and_tenant(self, mocked_post):
        mocked_post.return_value = self._mock_response({"delivered": 3})
        response = self.client.post("/api/integrations/sync/voice-ai", headers=self.admin_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"delivered": 3})
        mocked_post.assert_called_once_with(
            "https://voice-ai.example.com/integrations/crm/sync",
            json={"tenant_id": "7"},
            headers={"X-Sync-Api-Key": "voice-sync-key", "Content-Type": "application/json"},
            timeout=15,
        )

    @patch("routes.integrations.requests.post")
    def test_sync_chatbot_calls_the_configured_url_with_the_service_key_and_tenant(self, mocked_post):
        mocked_post.return_value = self._mock_response({"delivered": 1})
        response = self.client.post("/api/integrations/sync/chatbot", headers=self.admin_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"delivered": 1})
        mocked_post.assert_called_once_with(
            "https://chatbot.example.com/api/leads/sync-crm",
            json={"tenant_id": "tenant-abc"},
            headers={"X-Sync-Api-Key": "chatbot-sync-key", "Content-Type": "application/json"},
            timeout=15,
        )

    def test_sync_voice_ai_requires_login(self):
        response = self.client.post("/api/integrations/sync/voice-ai")
        self.assertEqual(response.status_code, 401)

    def test_sync_chatbot_requires_login(self):
        response = self.client.post("/api/integrations/sync/chatbot")
        self.assertEqual(response.status_code, 401)

    def test_sync_voice_ai_is_disabled_when_not_configured(self):
        self.app.config.update(VOICE_AI_SYNC_URL="")
        with patch("routes.integrations.requests.post") as mocked_post:
            response = self.client.post("/api/integrations/sync/voice-ai", headers=self.admin_headers)
        self.assertEqual(response.status_code, 503)
        mocked_post.assert_not_called()

    def test_sync_chatbot_is_disabled_when_not_configured(self):
        self.app.config.update(CHATBOT_SYNC_URL="")
        with patch("routes.integrations.requests.post") as mocked_post:
            response = self.client.post("/api/integrations/sync/chatbot", headers=self.admin_headers)
        self.assertEqual(response.status_code, 503)
        mocked_post.assert_not_called()

    def test_new_tenant_cannot_use_legacy_sync_or_call_configuration(self):
        db.session.add(Tenant(id=2, name="Fresh Tenant", slug="fresh-tenant", status="active"))
        db.session.flush()
        owner = User(name="Fresh Owner", email="fresh@example.com", role="admin", is_active=1, tenant_id=2)
        owner.set_password("Password@123")
        lead = Lead(name="Fresh Lead", phone="9000000000", service="Course", tenant_id=2)
        db.session.add_all([owner, lead])
        db.session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(owner.id))}"}
        self.app.config.update(VOICE_AI_CALL_URL="https://voice-ai.example.com/call", VOICE_AI_CALL_CAMPAIGN_ID="9")
        with patch("routes.integrations.requests.post") as mocked_post:
            self.assertEqual(self.client.post("/api/integrations/sync/voice-ai", headers=headers).status_code, 503)
            self.assertEqual(self.client.post("/api/integrations/sync/chatbot", headers=headers).status_code, 503)
            self.assertEqual(self.client.post(f"/api/integrations/leads/{lead.id}/call", headers=headers).status_code, 503)
            mocked_post.assert_not_called()

    @patch("routes.integrations.requests.post")
    def test_sync_voice_ai_reports_an_unreachable_upstream_without_raising(self, mocked_post):
        import requests
        mocked_post.side_effect = requests.ConnectionError("boom")
        response = self.client.post("/api/integrations/sync/voice-ai", headers=self.admin_headers)
        self.assertEqual(response.status_code, 502)


if __name__ == "__main__":
    unittest.main()
