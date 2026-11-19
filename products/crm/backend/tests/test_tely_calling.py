"""Tely IVR calling: server-side call start and the signed call-result webhook."""
import hashlib
import hmac
import json
import os
import unittest
from unittest.mock import MagicMock, patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-tely-secret-key-over-32-bytes!!"
os.environ["JWT_SECRET_KEY"] = "test-tely-jwt-key-over-32-bytes!!!!"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import ActivityLog, Integration, IntegrationReceipt, Lead, Tenant, User

SECRET = "whsec-test-tely"


class TelyCallingTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True, GROQ_API_KEY="", CRM_PUBLIC_API_URL="https://crm.example.com",
            TELY_API_KEY="tely_test_key", TELY_WEBHOOK_SECRET=SECRET,
            TELY_CALLS_URL="https://tely.example.com/api/v1/calls",
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=7, name="DigiDARA", slug="digidara", status="active"),
            Tenant(id=8, name="Other", slug="other", status="active"),
        ])
        db.session.flush()
        self.admin = self._user(7, "admin", "owner@example.com")
        self.other_admin = self._user(8, "admin", "other@example.com")
        self.integration = Integration(tenant_id=7, name="Tely Calling", type="tely", is_active=True, config={})
        db.session.add(self.integration)
        self.lead = Lead(tenant_id=7, name="Ravi Kumar", phone="+919876543210", service="Course")
        self.other_lead = Lead(tenant_id=8, name="Other Lead", phone="+919000000001", service="Course")
        db.session.add_all([self.lead, self.other_lead])
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def _user(self, tenant_id, role, email):
        user = User(name=email, email=email, role=role, is_active=1, tenant_id=tenant_id)
        user.set_password("Password@123")
        db.session.add(user)
        db.session.flush()
        return user

    def _auth(self, user):
        return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}

    def _post_event(self, payload, secret=SECRET, integration_id=None):
        raw = json.dumps(payload).encode()
        signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        return self.client.post(
            f"/api/integrations/tely/webhook/{integration_id or self.integration.id}",
            data=raw, headers={"Content-Type": "application/json", "X-Tely-Signature": signature},
        )

    # ---- starting a call -------------------------------------------------

    @patch("routes.integrations.requests.post")
    def test_call_sends_lead_and_staff_to_tely(self, post):
        post.return_value = MagicMock(ok=True, status_code=200, json=lambda: {"call_id": "c-1"})
        response = self.client.post(f"/api/integrations/leads/{self.lead.id}/tely-call", headers=self._auth(self.admin))
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["call_id"], "c-1")
        _, kwargs = post.call_args
        self.assertEqual(kwargs["headers"]["X-API-Key"], "tely_test_key")
        self.assertEqual(kwargs["json"]["to"], "+919876543210")
        self.assertEqual(kwargs["json"]["staff_email"], "owner@example.com")
        self.assertEqual(kwargs["json"]["crm_lead_id"], str(self.lead.id))
        self.assertTrue(ActivityLog.query.filter_by(action="tely_call_started", entity_id=self.lead.id).first())

    @patch("routes.integrations.requests.post")
    def test_call_reports_tely_refusal(self, post):
        post.return_value = MagicMock(ok=False, status_code=400, json=lambda: {"message": "Unknown staff email"})
        response = self.client.post(f"/api/integrations/leads/{self.lead.id}/tely-call", headers=self._auth(self.admin))
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.get_json()["message"], "Unknown staff email")

    @patch("routes.integrations.requests.post")
    def test_call_requires_tely_entitlement(self, post):
        response = self.client.post(f"/api/integrations/leads/{self.other_lead.id}/tely-call", headers=self._auth(self.other_admin))
        self.assertEqual(response.status_code, 403)
        post.assert_not_called()

    def test_call_requires_server_key(self):
        self.app.config["TELY_API_KEY"] = ""
        response = self.client.post(f"/api/integrations/leads/{self.lead.id}/tely-call", headers=self._auth(self.admin))
        self.assertEqual(response.status_code, 503)

    # ---- call-result webhook ---------------------------------------------

    def test_signed_result_lands_on_lead_timeline(self):
        response = self._post_event({"event": "ai.completed", "data": {
            "call_id": "c-1", "crm_lead_id": str(self.lead.id), "summary": "Wants the weekend batch.",
            "overall_score": 82, "lead_temperature": "hot", "next_action": "Send fee details",
        }})
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["lead_id"], self.lead.id)
        log = ActivityLog.query.filter_by(action="tely_ai_completed", entity_id=self.lead.id).one()
        self.assertEqual(log.tenant_id, 7)
        self.assertIn("Wants the weekend batch.", log.entity_name)
        self.assertIn("Next: Send fee details", log.entity_name)
        timeline = self.client.get(f"/api/leads/{self.lead.id}/timeline", headers=self._auth(self.admin)).get_json()
        self.assertTrue(any(item["title"] == "Tely Ai Completed" for item in timeline))

    def test_completed_call_updates_last_contacted(self):
        self._post_event({"event": "call.completed", "data": {"call_id": "c-2", "crm_lead_id": str(self.lead.id), "duration": 125}})
        lead = db.session.get(Lead, self.lead.id)
        self.assertIsNotNone(lead.last_contacted)
        self.assertIn("2m 05s", ActivityLog.query.filter_by(action="tely_call_completed").one().entity_name)

    def test_bad_signature_is_rejected(self):
        response = self._post_event({"event": "call.completed", "data": {"crm_lead_id": str(self.lead.id)}}, secret="wrong")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(ActivityLog.query.filter(ActivityLog.action.like("tely_%")).count(), 0)

    def test_duplicate_event_is_recorded_once(self):
        payload = {"event": "call.completed", "data": {"call_id": "c-3", "crm_lead_id": str(self.lead.id)}}
        self.assertEqual(self._post_event(payload).get_json()["status"], "recorded")
        self.assertEqual(self._post_event(payload).get_json()["status"], "duplicate")
        self.assertEqual(ActivityLog.query.filter_by(action="tely_call_completed").count(), 1)

    def test_lead_from_another_workspace_is_never_touched(self):
        response = self._post_event({"event": "call.completed", "data": {"call_id": "c-4", "crm_lead_id": str(self.other_lead.id)}})
        self.assertEqual(response.get_json()["status"], "unmatched")
        self.assertEqual(ActivityLog.query.filter_by(entity_id=self.other_lead.id).count(), 0)
        self.assertEqual(IntegrationReceipt.query.filter_by(source_system="tely").count(), 1)

    def test_falls_back_to_phone_when_lead_id_missing(self):
        response = self._post_event({"event": "call.missed", "data": {"call_id": "c-5", "customer_phone": "9876543210"}})
        self.assertEqual(response.get_json()["lead_id"], self.lead.id)

    def test_inactive_integration_returns_404(self):
        self.integration.is_active = False
        db.session.commit()
        response = self._post_event({"event": "call.completed", "data": {"crm_lead_id": str(self.lead.id)}})
        self.assertEqual(response.status_code, 404)

    def test_admin_sees_webhook_url(self):
        data = self.client.get("/api/integrations/tely", headers=self._auth(self.admin)).get_json()
        self.assertTrue(data["enabled"])
        self.assertEqual(data["webhook_url"], f"https://crm.example.com/api/integrations/tely/webhook/{self.integration.id}")
        self.assertTrue(data["api_key_configured"] and data["webhook_secret_configured"])
        self.assertFalse(self.client.get("/api/integrations/tely", headers=self._auth(self.other_admin)).get_json()["enabled"])


if __name__ == "__main__":
    unittest.main()
