"""Incoming lead webhook: an outside tool POSTs leads to a workspace's private URL."""
import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-inbound-secret-key-over-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-inbound-jwt-key-over-32-bytes!!"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import ActivityLog, InboundWebhook, Lead, Tenant, User


@patch("routes.integrations.send_lead_acknowledgement")
class InboundWebhookTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, GROQ_API_KEY="", CRM_PUBLIC_API_URL="https://crm.example.com")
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
        self.staff = self._user(7, "employee", "staff@example.com")
        self.other_admin = self._user(8, "admin", "other@example.com")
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

    def _generate(self, user=None):
        response = self.client.post("/api/integrations/inbound-webhook", headers=self._auth(user or self.admin))
        self.assertEqual(response.status_code, 201)
        url = response.get_json()["url"]
        self.assertTrue(url.startswith("https://crm.example.com/api/integrations/inbound/"))
        return url.split("https://crm.example.com", 1)[1]

    def test_lead_lands_in_the_urls_workspace_unassigned(self, _ack):
        path = self._generate()
        response = self.client.post(path, json={"Full Name": "Priya", "Mobile": "9876543210", "Email": "p@example.com", "Course": "GenAI"})
        self.assertEqual(response.status_code, 201)
        lead = Lead.query.one()
        self.assertEqual((lead.tenant_id, lead.name, lead.phone, lead.source_system, lead.assigned_to), (7, "Priya", "9876543210", "webhook", None))

    def test_list_and_leads_wrapper_and_phone_matching(self, _ack):
        path = self._generate()
        self.client.post(path, json=[{"name": "A", "phone": "9000000001"}, {"name": "B", "phone": "9000000002"}])
        response = self.client.post(path, json={"leads": [{"name": "A again", "phone": "9000000001"}]})
        self.assertEqual(response.get_json()["updated"], 1)
        self.assertEqual(Lead.query.count(), 2)

    def test_sender_ids_cannot_match_another_workspaces_lead(self, _ack):
        db.session.add(Lead(name="Other", phone="9111111111", service="x", tenant_id=8, source_system="webhook", external_id="abc"))
        db.session.commit()
        path = self._generate()
        self.client.post(path, json={"id": "abc", "name": "Mine", "phone": "9222222222"})
        self.assertEqual(Lead.query.filter_by(tenant_id=8).one().name, "Other")
        self.assertEqual(Lead.query.filter_by(tenant_id=7).one().name, "Mine")

    def test_missing_phone_is_skipped(self, _ack):
        path = self._generate()
        response = self.client.post(path, json={"name": "No Phone"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["skipped"][0]["reason"], "Phone is required")
        self.assertEqual(Lead.query.count(), 0)

    def test_unknown_or_regenerated_url_is_rejected(self, _ack):
        old = self._generate()
        new = self._generate()
        self.assertEqual(self.client.post(old, json={"name": "X", "phone": "9333333333"}).status_code, 404)
        self.assertEqual(self.client.post(new, json={"name": "X", "phone": "9333333333"}).status_code, 201)
        self.assertEqual(self.client.post("/api/integrations/inbound/not-a-real-token", json={"phone": "1"}).status_code, 404)

    def test_disabled_url_stops_working(self, _ack):
        path = self._generate()
        self.client.delete("/api/integrations/inbound-webhook", headers=self._auth(self.admin))
        self.assertEqual(self.client.post(path, json={"name": "X", "phone": "9444444444"}).status_code, 404)

    def test_token_is_stored_only_as_a_hash(self, _ack):
        path = self._generate()
        token = path.rsplit("/", 1)[1]
        stored = InboundWebhook.query.one()
        self.assertNotEqual(stored.token_hash, token)
        self.assertEqual(stored.token_hint, token[-4:])
        status = self.client.get("/api/integrations/inbound-webhook", headers=self._auth(self.admin)).get_json()
        self.assertNotIn("url", status)

    def test_only_admins_manage_the_url_and_only_their_own(self, _ack):
        self.assertEqual(self.client.post("/api/integrations/inbound-webhook", headers=self._auth(self.staff)).status_code, 403)
        self._generate()
        self.assertFalse(self.client.get("/api/integrations/inbound-webhook", headers=self._auth(self.other_admin)).get_json()["configured"])

    def test_batch_size_and_body_shape_are_limited(self, _ack):
        path = self._generate()
        self.assertEqual(self.client.post(path, json=[{"phone": str(9000000000 + i)} for i in range(101)]).status_code, 413)
        self.assertEqual(self.client.post(path, data="not json", content_type="text/plain").status_code, 400)

    def test_rate_limit_per_url(self, _ack):
        self.app.config["INBOUND_WEBHOOK_RATE_LIMIT"] = 2
        path = self._generate()
        codes = [self.client.post(path, json={"name": "R", "phone": "9555555555"}).status_code for _ in range(3)]
        self.assertEqual(codes[-1], 429)

    def test_voice_ai_webhook_envelope_is_accepted(self, _ack):
        path = self._generate()
        body = {"event": "lead.call_completed", "event_id": "voice.call.completed:11", "workspace_id": 42,
                "lead": {"name": "Harini", "phone": "9159075022", "email": None, "temperature": "warm", "interest": "GenAI"}}
        self.assertEqual(self.client.post(path, json=body).status_code, 201)
        lead = Lead.query.one()
        self.assertEqual((lead.name, lead.phone, lead.service, lead.tenant_id), ("Harini", "9159075022", "GenAI", 7))

    def test_partial_update_never_wipes_existing_values(self, _ack):
        path = self._generate()
        self.client.post(path, json={"name": "Full", "phone": "9777777777", "email": "full@example.com", "service": "Data Analytics"})
        self.client.post(path, json={"phone": "9777777777", "message": "Called back"})
        lead = Lead.query.one()
        self.assertEqual((lead.name, lead.email, lead.service), ("Full", "full@example.com", "Data Analytics"))
        self.assertIsNone(lead.notes)
        self.assertEqual(ActivityLog.query.filter_by(action="integration_note_added").one().meta, "Called back")

    def test_inbound_preserves_lifecycle_notes_assignment_and_category_fields(self, _ack):
        lead = Lead(name="Keep", phone="9888888888", email="keep@example.com", service="Keep",
                    tenant_id=7, assigned_to=self.staff.id, status="won", notes="Manual",
                    lead_category="business", company="Keep company", business_requirement="Keep requirement")
        db.session.add(lead)
        db.session.commit()
        path = self._generate()
        self.client.post(path, json={"lead": {"phone": "9888888888", "name": "", "email": "", "status": "new",
                                             "category": "course", "summary": "New call", "assigned_to": self.admin.id}})
        db.session.refresh(lead)
        self.assertEqual((lead.name, lead.email, lead.status, lead.notes), ("Keep", "keep@example.com", "won", "Manual"))
        self.assertEqual((lead.assigned_to, lead.company, lead.business_requirement), (self.staff.id, "Keep company", "Keep requirement"))
        self.assertIn("New call", ActivityLog.query.filter_by(action="integration_note_added").one().meta)

    def test_inbound_event_replay_is_not_a_second_update(self, _ack):
        path = self._generate()
        payload = {"event_id": "voice.call.completed:100", "lead": {"source": "voice_ai", "phone": "9888888888", "name": "First"}}
        first = self.client.post(path, json=payload)
        payload["lead"]["name"] = "Changed"
        second = self.client.post(path, json=payload)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(Lead.query.one().name, "First")
        self.assertTrue(second.get_json()["results"][0]["replayed"])
        self.assertEqual(ActivityLog.query.filter_by(action="integration_lead_received").count(), 1)

    def test_inbound_receipt_is_scoped_to_urls_workspace(self, _ack):
        payload = {"event_id": "same-event", "phone": "9777777777"}
        p1, p2 = self._generate(), self._generate(self.other_admin)
        self.assertEqual(self.client.post(p1, json=payload).status_code, 201)
        self.assertEqual(self.client.post(p2, json=payload).status_code, 201)
        self.assertEqual(Lead.query.count(), 2)

    def test_unknown_url_miss_limit_is_enforced(self, _ack):
        statuses = [self.client.post("/api/integrations/inbound/invalid", json={"phone": "9888888888"}).status_code for _ in range(21)]
        self.assertEqual(statuses[:20], [404] * 20)
        self.assertEqual(statuses[20], 429)

    def test_sender_temperature_sets_the_lead_temperature(self, _ack):
        path = self._generate()
        self.client.post(path, json={"lead": {"name": "Hot One", "phone": "9888888888", "temperature": "hot"}})
        self.assertEqual(Lead.query.one().tag, "hot")

    def test_usage_is_shown_in_settings(self, _ack):
        path = self._generate()
        self.client.post(path, json={"name": "U", "phone": "9666666666"})
        status = self.client.get("/api/integrations/inbound-webhook", headers=self._auth(self.admin)).get_json()
        self.assertEqual(status["use_count"], 1)
        self.assertIsNotNone(status["last_used_at"])


if __name__ == "__main__":
    unittest.main()
