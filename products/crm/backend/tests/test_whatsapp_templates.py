import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-whatsapp-templates-secret-key-long"
os.environ["JWT_SECRET_KEY"] = "test-whatsapp-templates-jwt-key-long"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Integration, MessageLog, Tenant, User, WhatsAppTemplate, WhatsAppTemplateTrigger
from services.operational_template_service import send_operational_template
from services.whatsapp_template_status import process_template_status_webhook


class WhatsAppTemplateLifecycleTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all(); db.create_all()
        db.session.add_all([
            Tenant(id=1, name="Tenant A", slug="tenant-a", status="active"),
            Tenant(id=2, name="Tenant B", slug="tenant-b", status="active"),
        ])
        db.session.flush()
        self.admin_a = User(name="Admin A", email="wa-a@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin_b = User(name="Admin B", email="wa-b@example.com", role="admin", is_active=1, tenant_id=2)
        self.admin_a.set_password("Admin@1234"); self.admin_b.set_password("Admin@1234")
        db.session.add_all([self.admin_a, self.admin_b]); db.session.flush()
        db.session.add_all([
            Integration(tenant_id=1, name="WhatsApp", type="whatsapp", is_active=True, config={"api_key": "secret-a", "sender_number": "phone-a", "waba_id": "waba-a", "app_id": "app-a"}),
            Integration(tenant_id=2, name="WhatsApp", type="whatsapp", is_active=True, config={"api_key": "secret-b", "sender_number": "phone-b", "waba_id": "waba-b", "app_id": "app-b"}),
        ])
        db.session.commit()
        self.client = self.app.test_client()
        self.headers_a = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin_a.id))}"}
        self.headers_b = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin_b.id))}"}

    def tearDown(self):
        db.session.remove(); db.drop_all(); self.context.pop()

    @patch("routes.whatsapp_templates.submit_whatsapp_template")
    def test_two_tenants_submit_same_blueprint_independently(self, submit):
        submit.side_effect = [
            {"ok": True, "data": {"id": "meta-a", "status": "PENDING", "category": "UTILITY"}},
            {"ok": True, "data": {"id": "meta-b", "status": "PENDING", "category": "UTILITY"}},
        ]
        payload = {"blueprint_key": "lead_welcome", "name": "digidara_lead_welcome", "language": "en", "sample_values": ["Priya", "Tenant", "Course"]}
        self.assertEqual(self.client.post("/api/whatsapp-templates/submit", headers=self.headers_a, json=payload).status_code, 201)
        self.assertEqual(self.client.post("/api/whatsapp-templates/submit", headers=self.headers_b, json=payload).status_code, 201)
        self.assertEqual(WhatsAppTemplate.query.filter_by(tenant_id=1).one().meta_template_id, "meta-a")
        self.assertEqual(WhatsAppTemplate.query.filter_by(tenant_id=2).one().meta_template_id, "meta-b")
        listed = self.client.get("/api/whatsapp-templates", headers=self.headers_a).get_json()["templates"]
        self.assertEqual([item["meta_template_id"] for item in listed], ["meta-a"])

    @patch("routes.whatsapp_templates.submit_whatsapp_template")
    def test_text_and_image_submission_payloads_include_examples(self, submit):
        submit.return_value = {"ok": True, "data": {"id": "meta-image", "status": "PENDING"}}
        response = self.client.post("/api/whatsapp-templates/submit", headers=self.headers_a, json={
            "name": "october_offer", "language": "en", "category": "MARKETING",
            "body": "Hi {{1}}, see our {{2}}.", "sample_values": ["Priya", "October offer"],
            "header_type": "IMAGE", "sample_media_handle": "sample-handle", "sample_media_filename": "offer.jpg",
        })
        self.assertEqual(response.status_code, 201)
        payload = submit.call_args.args[0]
        self.assertEqual(payload["components"][0]["example"]["header_handle"], ["sample-handle"])
        self.assertEqual(payload["components"][1]["example"]["body_text"], [["Priya", "October offer"]])

    def test_webhook_status_is_routed_by_waba_and_template(self):
        db.session.add_all([
            WhatsAppTemplate(tenant_id=1, meta_template_id="same", name="welcome", language="en", status="PENDING", components=[], waba_id="waba-a"),
            WhatsAppTemplate(tenant_id=2, meta_template_id="same", name="welcome", language="en", status="PENDING", components=[], waba_id="waba-b"),
        ])
        db.session.commit()
        count = process_template_status_webhook({"entry": [{"id": "waba-a", "changes": [{"field": "message_template_status_update", "value": {"message_template_id": "same", "event": "REJECTED", "reason": "Example values are unclear"}}]}]})
        self.assertEqual(count, 1)
        self.assertEqual(WhatsAppTemplate.query.filter_by(tenant_id=1).one().status, "REJECTED")
        self.assertEqual(WhatsAppTemplate.query.filter_by(tenant_id=2).one().status, "PENDING")

    @patch("services.operational_template_service.send_whatsapp_template")
    def test_operational_trigger_sends_once(self, sender):
        sender.return_value = {"ok": True, "data": {"messages": [{"id": "wamid.once"}]}}
        template = WhatsAppTemplate(tenant_id=1, meta_template_id="approved", name="lead_welcome", language="en", category="UTILITY", status="APPROVED", components=[], body_text="Hi {{1}} from {{2}} about {{3}}.")
        db.session.add(template); db.session.flush()
        db.session.add(WhatsAppTemplateTrigger(tenant_id=1, event_key="lead_created", enabled=True, template_id=template.id)); db.session.commit()
        first = send_operational_template("lead_created", 1, "9876543210", ["Priya", "Tenant A", "Course"], "lead", 44, "Priya", "lead:44")
        db.session.commit()
        second = send_operational_template("lead_created", 1, "9876543210", ["Priya", "Tenant A", "Course"], "lead", 44, "Priya", "lead:44")
        self.assertTrue(first["ok"]); self.assertTrue(second["duplicate"])
        self.assertEqual(sender.call_count, 1)
        self.assertEqual(MessageLog.query.filter_by(tenant_id=1).count(), 1)

    def test_authentication_templates_are_not_campaign_eligible(self):
        db.session.add_all([
            WhatsAppTemplate(tenant_id=1, meta_template_id="auth", name="login_otp", language="en", category="AUTHENTICATION", status="APPROVED", components=[], is_campaign_eligible=False),
            WhatsAppTemplate(tenant_id=1, meta_template_id="marketing", name="offer", language="en", category="MARKETING", status="APPROVED", components=[], is_campaign_eligible=True),
        ])
        db.session.commit()
        names = [item["name"] for item in self.client.get("/api/campaigns/templates", headers=self.headers_a).get_json()["items"]]
        self.assertEqual(names, ["offer"])


if __name__ == "__main__":
    unittest.main()
