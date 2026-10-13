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
from models import Lead, RolePermission, Tenant, TenantSyncSource, User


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
        self.staff = User(name="Staff", email="staff@example.com", role="staff", is_active=1, tenant_id=1)
        self.admin.set_password("Password@123")
        self.staff.set_password("Password@123")
        db.session.add_all([self.admin, self.staff])
        db.session.add_all([
            TenantSyncSource(crm_tenant_id=1, source_system="voice_ai", source_tenant_id="7"),
            TenantSyncSource(crm_tenant_id=1, source_system="chatbot", source_tenant_id="tenant-abc"),
        ])
        db.session.commit()

        self.admin_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}
        self.staff_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.staff.id))}"}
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
        self.assertEqual(response.get_json(), {
            "delivered": 3, "remaining": 0, "created": 0, "updated": 3,
            "accepted": 3, "skipped": 0, "rejected": 0, "gave_up": 0, "failed": 0,
            "tiers": ["hot", "warm", "cold", "unrated"],
        })
        mocked_post.assert_called_once_with(
            "https://voice-ai.example.com/integrations/crm/sync",
            json={"tenant_id": "7"},
            headers={"X-Sync-Api-Key": "voice-sync-key", "Content-Type": "application/json"},
            timeout=30,
        )

    @patch("routes.integrations.requests.post")
    def test_sync_chatbot_calls_the_configured_url_with_the_service_key_and_tenant(self, mocked_post):
        mocked_post.return_value = self._mock_response({"delivered": 1})
        response = self.client.post("/api/integrations/sync/chatbot", headers=self.admin_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"delivered": 1})
        mocked_post.assert_called_once_with(
            "https://chatbot.example.com/api/leads/sync-crm",
            json={"tenant_id": "tenant-abc", "background": True},
            headers={"X-Sync-Api-Key": "chatbot-sync-key", "Content-Type": "application/json"},
            timeout=30,
        )

    def test_sync_voice_ai_requires_login(self):
        response = self.client.post("/api/integrations/sync/voice-ai")
        self.assertEqual(response.status_code, 401)

    def test_sync_chatbot_requires_login(self):
        response = self.client.post("/api/integrations/sync/chatbot")
        self.assertEqual(response.status_code, 401)

    def test_revoked_lead_create_permission_blocks_product_sync_buttons_backend(self):
        db.session.add(RolePermission(tenant_id=1, role="staff", page_key="leads", action="create", allowed=0))
        db.session.commit()
        with patch("routes.integrations.requests.post") as mocked_post:
            voice = self.client.post("/api/integrations/sync/voice-ai", headers=self.staff_headers)
            chatbot = self.client.post("/api/integrations/sync/chatbot", headers=self.staff_headers)
        self.assertEqual(voice.status_code, 403)
        self.assertEqual(chatbot.status_code, 403)
        mocked_post.assert_not_called()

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

    @patch("routes.integrations.requests.post")
    def test_sync_voice_ai_reports_an_unreachable_upstream_without_raising(self, mocked_post):
        import requests
        mocked_post.side_effect = requests.ConnectionError("boom")
        response = self.client.post("/api/integrations/sync/voice-ai", headers=self.admin_headers)
        self.assertEqual(response.status_code, 502)


    @patch("routes.integrations.requests.post")
    def test_sync_voice_ai_sends_only_the_chosen_tiers(self, mocked_post):
        mocked_post.return_value = self._mock_response({"delivered": 2, "remaining": 5})
        response = self.client.post("/api/integrations/sync/voice-ai", json={"tiers": ["warm", "hot", "bogus"]}, headers=self.admin_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(mocked_post.call_args.kwargs["json"], {"tenant_id": "7", "tiers": ["hot", "warm"]})
        self.assertEqual(response.get_json()["remaining"], 5)

    @patch("routes.integrations.requests.post")
    def test_sync_voice_ai_passes_not_called_only_when_ticked(self, mocked_post):
        mocked_post.return_value = self._mock_response({"delivered": 16, "remaining": 0})
        self.client.post("/api/integrations/sync/voice-ai", json={"tiers": ["hot", "not_called"]}, headers=self.admin_headers)
        self.assertEqual(mocked_post.call_args.kwargs["json"]["tiers"], ["hot", "not_called"])

    @patch("routes.integrations.requests.post")
    def test_sync_voice_ai_rejects_an_empty_tier_choice(self, mocked_post):
        response = self.client.post("/api/integrations/sync/voice-ai", json={"tiers": []}, headers=self.admin_headers)
        self.assertEqual(response.status_code, 400)
        mocked_post.assert_not_called()

    @patch("routes.integrations.requests.post")
    def test_voice_ai_summary_asks_voice_ai_for_the_linked_tenants_counts(self, mocked_post):
        counts = {"hot": 3, "warm": 8, "cold": 0, "unrated": 2, "total": 13}
        mocked_post.return_value = self._mock_response(counts)
        response = self.client.get("/api/integrations/sync/voice-ai/summary", headers=self.admin_headers)
        self.assertEqual(response.get_json(), counts)
        self.assertEqual(mocked_post.call_args.args[0], "https://voice-ai.example.com/integrations/crm/pending-summary")
        self.assertEqual(mocked_post.call_args.kwargs["json"], {"tenant_id": "7"})

    @patch("routes.integrations.requests.post")
    def test_last_sync_is_shown_on_the_connection(self, mocked_post):
        mocked_post.return_value = self._mock_response({"delivered": 4, "remaining": 0})
        self.client.post("/api/integrations/sync/voice-ai", headers=self.admin_headers)
        items = self.client.get("/api/integrations/connections", headers=self.admin_headers).get_json()["items"]
        voice = next(item for item in items if item["source_system"] == "voice_ai")
        self.assertEqual(voice["last_sync"]["delivered"], 4)

    @patch("routes.integrations.requests.post")
    def test_sync_summary_reports_explicit_outcomes(self, mocked_post):
        mocked_post.return_value = self._mock_response({"delivered": 2, "accepted": 2, "rejected": 3, "gave_up": 2, "failed": 1, "remaining": 4, "created": 1, "updated": 1})
        response = self.client.post("/api/integrations/sync/voice-ai", headers=self.admin_headers)
        result = response.get_json()
        self.assertEqual({key: result[key] for key in ("accepted", "rejected", "gave_up", "failed", "created", "updated")},
                         {"accepted": 2, "rejected": 3, "gave_up": 2, "failed": 1, "created": 1, "updated": 1})

    @patch("routes.integrations.requests.post")
    def test_automation_alias_uses_only_linked_workspace_and_reports_results(self, mocked_post):
        mocked_post.return_value = self._mock_response({"delivered":2,"accepted":2,"rejected":1,"remaining":0})
        result = self.client.post("/api/integrations/sync/automation",headers=self.admin_headers)
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.get_json()["rejected"],1)
        self.assertEqual(mocked_post.call_args.kwargs["json"],{"tenant_id":"tenant-abc","background":True})
        db.session.delete(TenantSyncSource.query.filter_by(source_system="chatbot").one());db.session.commit()
        mocked_post.reset_mock()
        self.assertEqual(self.client.post("/api/integrations/sync/automation",headers=self.admin_headers).status_code,409)
        mocked_post.assert_not_called()


    @patch("routes.integrations.requests.get")
    def test_automation_job_poll_uses_current_link_and_service_key(self, get):
        get.return_value=self._mock_response({"status":"completed","delivered":45})
        job="01234567-1234-1234-1234-012345678901"
        response=self.client.get(f"/api/integrations/sync/automation/jobs/{job}",headers=self.admin_headers)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.get_json()["delivered"],45)
        self.assertEqual(get.call_args.kwargs["params"],{"tenant_id":"tenant-abc"})
        self.assertEqual(get.call_args.kwargs["headers"],{"X-Sync-Api-Key":"chatbot-sync-key"})
        db.session.delete(TenantSyncSource.query.filter_by(source_system="chatbot").one());db.session.commit()
        get.reset_mock()
        self.assertEqual(self.client.get(f"/api/integrations/sync/automation/jobs/{job}",headers=self.admin_headers).status_code,409)
        get.assert_not_called()

    @patch("routes.integrations.requests.get")
    def test_automation_job_poll_rejects_invalid_id(self,get):
        result=self.client.get("/api/integrations/sync/automation/jobs/not-a-uuid",headers=self.admin_headers)
        self.assertEqual(result.status_code,400)
        get.assert_not_called()


    @patch("routes.integrations.requests.post")
    def test_four_automation_buttons_forward_only_the_selected_channel(self, post):
        for channel in ("chatbot","whatsapp","instagram","messenger"):
            with self.subTest(channel=channel):
                post.reset_mock()
                post.return_value=self._mock_response({"job_id":"job","status":"queued","channel":channel})
                result=self.client.post(f"/api/integrations/sync/automation/{channel}",json={"tenant_id":"another-tenant","channel":"email"},headers=self.admin_headers)
                self.assertEqual(result.status_code,200)
                self.assertEqual(result.get_json()["channel"],channel)
                self.assertEqual(post.call_args.kwargs["json"],{"tenant_id":"tenant-abc","background":True,"channel":channel})
                self.assertEqual(post.call_args.kwargs["headers"]["X-Sync-Api-Key"],"chatbot-sync-key")

    @patch("routes.integrations.requests.post")
    def test_unknown_or_unlinked_channel_never_triggers_delivery(self, post):
        self.assertEqual(self.client.post("/api/integrations/sync/automation/email",headers=self.admin_headers).status_code,400)
        db.session.delete(TenantSyncSource.query.filter_by(source_system="chatbot").one());db.session.commit()
        for channel in ("chatbot","whatsapp","instagram","messenger"):
            self.assertEqual(self.client.post(f"/api/integrations/sync/automation/{channel}",headers=self.admin_headers).status_code,409)
        post.assert_not_called()

    @patch("routes.integrations.requests.post")
    def test_channel_sync_requires_lead_create_permission(self, post):
        db.session.add(RolePermission(tenant_id=1,role="staff",page_key="leads",action="create",allowed=0))
        db.session.commit()
        for channel in ("chatbot","whatsapp","instagram","messenger"):
            self.assertEqual(self.client.post(f"/api/integrations/sync/automation/{channel}").status_code,401)
            self.assertEqual(self.client.post(f"/api/integrations/sync/automation/{channel}",headers=self.staff_headers).status_code,403)
        post.assert_not_called()

    @patch("routes.integrations.requests.get")
    def test_channel_poll_reports_missing_phone_and_rejects_wrong_channel_job(self, get):
        job="01234567-1234-1234-1234-012345678901"
        get.return_value=self._mock_response({"status":"completed","channel":"instagram","delivered":2,"missing_phone":3})
        result=self.client.get(f"/api/integrations/sync/automation/instagram/jobs/{job}",headers=self.admin_headers)
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.get_json()["missing_phone"],3)
        self.assertEqual(get.call_args.kwargs["params"],{"tenant_id":"tenant-abc"})
        wrong=self.client.get(f"/api/integrations/sync/automation/messenger/jobs/{job}",headers=self.admin_headers)
        self.assertEqual(wrong.status_code,404)
        get.reset_mock()
        self.assertEqual(self.client.get(f"/api/integrations/sync/automation/email/jobs/{job}",headers=self.admin_headers).status_code,400)
        get.assert_not_called()


    @patch("routes.integrations.requests.get")
    @patch("routes.integrations.requests.post")
    def test_four_selection_previews_are_read_only_and_use_the_current_link(self, post, get):
        from models import ActivityLog
        counts={"hot":1,"warm":2,"cold":3,"unrated":4,"not_chatted":5,"total":15,"missing_phone":1}
        get.return_value=self._mock_response(counts)
        for channel in ("chatbot","whatsapp","instagram","messenger"):
            with self.subTest(channel=channel):
                response=self.client.get(f"/api/integrations/sync/automation/{channel}/summary",query_string={"tenant_id":"different-workspace"},headers=self.admin_headers)
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.get_json(),counts)
                self.assertEqual(get.call_args.kwargs["params"],{"tenant_id":"tenant-abc","channel":channel})
        post.assert_not_called()
        self.assertEqual(ActivityLog.query.count(),0)

    @patch("routes.integrations.requests.post")
    def test_selected_groups_are_validated_and_forwarded_without_broadening(self, post):
        post.return_value=self._mock_response({"job_id":"job","status":"queued","channel":"instagram","tiers":["hot","not_chatted"]})
        result=self.client.post("/api/integrations/sync/automation/instagram",json={"tiers":["not_chatted","hot","hot"],"tenant_id":"another-tenant"},headers=self.admin_headers)
        self.assertEqual(result.status_code,200)
        self.assertEqual(post.call_args.kwargs["json"],{"tenant_id":"tenant-abc","background":True,"channel":"instagram","tiers":["hot","not_chatted"]})
        post.reset_mock()
        for tiers in ([],None,["not_called"],["invalid"],"hot",[1],[{}]):
            with self.subTest(tiers=tiers):
                self.assertEqual(self.client.post("/api/integrations/sync/automation/instagram",json={"tiers":tiers},headers=self.admin_headers).status_code,400)
        post.assert_not_called()

    @patch("routes.integrations.requests.get")
    def test_selection_preview_requires_permission_and_a_link(self, get):
        url="/api/integrations/sync/automation/instagram/summary"
        self.assertEqual(self.client.get(url).status_code,401)
        db.session.add(RolePermission(tenant_id=1,role="staff",page_key="leads",action="create",allowed=0));db.session.commit()
        self.assertEqual(self.client.get(url,headers=self.staff_headers).status_code,403)
        db.session.delete(TenantSyncSource.query.filter_by(source_system="chatbot").one());db.session.commit()
        self.assertEqual(self.client.get(url,headers=self.admin_headers).status_code,409)
        get.assert_not_called()

    @patch("routes.integrations.requests.post")
    def test_different_active_selection_returns_conflict_without_receiver_body(self, post):
        post.return_value=self._mock_response({"detail":"private receiver content"},status_code=409)
        result=self.client.post("/api/integrations/sync/automation/instagram",json={"tiers":["cold"]},headers=self.admin_headers)
        self.assertEqual(result.status_code,409)
        self.assertIn("different selection",result.get_json()["message"])
        self.assertNotIn("private",result.get_data(as_text=True))

if __name__ == "__main__":
    unittest.main()
