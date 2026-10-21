import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-campaign-send-secret"
os.environ["JWT_SECRET_KEY"] = "test-campaign-send-jwt-secret"

from flask_jwt_extended import create_access_token
from app import create_app
from extensions import db
from models import Campaign, CampaignRecipient, Lead, MessageLog, Tenant, User, WhatsAppTemplate
from services.campaign_service import process_due_campaigns, send_recipient


class CampaignSendTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()

        self.admin = User(
            name="Digidara Admin", login_id="admin", email="admin@digidaratechnologies.com",
            phone="+916369979579", role="admin", is_active=1, otp_enabled=0, tenant_id=1,
        )
        self.admin.set_password("Admin@1234")
        db.session.add(self.admin)

        self.hot_lead = Lead(
            name="Hot Lead", phone="+919999900001", email="hot@example.com", service="Course",
            tag="hot", marketing_opt_in=True, tenant_id=1,
        )
        self.cold_lead = Lead(
            name="Cold Lead", phone="+919999900002", email="cold@example.com", service="Course",
            tag="cold", marketing_opt_in=True, tenant_id=1,
        )
        self.opted_out_lead = Lead(
            name="Opted Out", phone="+919999900003", email="out@example.com", service="Course",
            tag="hot", marketing_opt_in=True, opted_out=True, tenant_id=1,
        )
        db.session.add_all([self.hot_lead, self.cold_lead, self.opted_out_lead])

        self.template = WhatsAppTemplate(
            agency_id=None, meta_template_id="diwali_promo_meta", name="diwali_promo",
            language="en", status="APPROVED", category="MARKETING",
            components=[{"type": "BODY", "text": "Hi {{1}}, special offer!"}],
            body_text="Hi {{1}}, special offer!", tenant_id=1,
        )
        db.session.add(self.template)
        db.session.commit()

        self.campaign = Campaign(
            name="Diwali Promo", channel="WhatsApp", audience="Hot leads",
            template_name="diwali_promo", template_language="en",
            audience_type="hot", audience_filter={"classification": "hot"},
            variable_mapping={"body": {"1": {"field": "name"}}},
            created_by=self.admin.id, tenant_id=1,
        )
        db.session.add(self.campaign)
        db.session.commit()

        self.client = self.app.test_client()
        token = create_access_token(identity=str(self.admin.id))
        self.headers = {"Authorization": f"Bearer {token}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def launch(self):
        return self.client.post(
            f"/api/campaigns/{self.campaign.id}/send", json={"confirmed": True}, headers=self.headers,
        )

    def test_launch_queues_only_eligible_hot_leads(self):
        response = self.launch()

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["status"], "queued")

        statuses = {r.recipient_name: r.status for r in CampaignRecipient.query.filter_by(campaign_id=self.campaign.id).all()}
        self.assertEqual(statuses.get("Hot Lead"), "queued")
        self.assertEqual(statuses.get("Opted Out"), "opted_out")
        # The cold lead never enters the audience snapshot at all (classification filter).
        self.assertNotIn("Cold Lead", statuses)

    def test_launch_rejects_an_unapproved_template(self):
        self.template.status = "PENDING"
        db.session.commit()

        response = self.launch()

        self.assertEqual(response.status_code, 400)
        self.assertIn("errors", response.get_json())
        refreshed = db.session.get(Campaign, self.campaign.id)
        self.assertEqual(refreshed.status, "draft")
        self.assertEqual(CampaignRecipient.query.filter_by(campaign_id=self.campaign.id, status="queued").count(), 0)

        self.template.status = "APPROVED"
        db.session.commit()



    @patch("services.communication_email_service.send_email", return_value={"ok": True})
    @patch("services.campaign_service.send_whatsapp_template")
    def test_worker_sends_via_meta_template_and_records_true_results(self, template_mock, _email_mock):
        self.launch()
        self.app.config["CAMPAIGN_SEND_ENABLED"] = True
        template_mock.return_value = {"ok": True, "status_code": 200, "data": {"messages": [{"id": "wamid.test123"}]}}

        result = process_due_campaigns()

        self.assertEqual(result["processed"], 1)
        template_mock.assert_called_once()
        self.assertEqual(template_mock.call_args.args[0], "919999900001")
        self.assertEqual(template_mock.call_args.args[1], "diwali_promo")
        self.assertEqual(template_mock.call_args.args[2], "en")
        self.assertEqual(template_mock.call_args.args[3], ["Hot Lead"])

        recipient = CampaignRecipient.query.filter_by(campaign_id=self.campaign.id, recipient_name="Hot Lead").one()
        self.assertEqual(recipient.status, "accepted")
        self.assertEqual(recipient.provider_message_id, "wamid.test123")

        logs = MessageLog.query.filter_by(campaign_id=self.campaign.id).all()
        self.assertEqual(len(logs), 2)
        whatsapp_log = next(log for log in logs if log.channel == "WhatsApp")
        email_log = next(log for log in logs if log.channel == "Email")
        self.assertEqual(whatsapp_log.status, "sent")
        self.assertEqual(whatsapp_log.recipient_phone, "919999900001")
        self.assertEqual(whatsapp_log.provider_message_id, "wamid.test123")
        self.assertEqual(email_log.status, "sent")

        campaign = db.session.get(Campaign, self.campaign.id)
        self.assertEqual(campaign.status, "completed")
        self.assertEqual(campaign.sent_count, 1)

    @patch("services.campaign_service.send_whatsapp_template")
    def test_worker_records_failed_whatsapp_and_email_attempt(self, template_mock):
        self.launch()
        self.app.config["CAMPAIGN_SEND_ENABLED"] = True
        template_mock.return_value = {"ok": False, "status_code": 500, "error": "provider error", "transient": False}

        result = process_due_campaigns()

        self.assertEqual(result["processed"], 1)
        recipient = CampaignRecipient.query.filter_by(campaign_id=self.campaign.id, recipient_name="Hot Lead").one()
        self.assertEqual(recipient.status, "failed")
        self.assertIn("provider error", recipient.error_message or "")
        self.assertEqual(MessageLog.query.filter_by(campaign_id=self.campaign.id, channel="WhatsApp").count(), 0)
        self.assertEqual(MessageLog.query.filter_by(campaign_id=self.campaign.id, channel="Email").count(), 1)

    @patch("services.campaign_service.send_whatsapp_template")
    def test_send_recipient_cannot_double_send_the_same_recipient(self, template_mock):
        self.launch()
        self.app.config["CAMPAIGN_SEND_ENABLED"] = True
        template_mock.return_value = {"ok": True, "status_code": 200, "data": {"messages": [{"id": "wamid.once"}]}}

        recipient = CampaignRecipient.query.filter_by(campaign_id=self.campaign.id, recipient_name="Hot Lead").one()
        self.assertTrue(send_recipient(recipient))
        self.assertFalse(send_recipient(recipient))
        self.assertEqual(template_mock.call_count, 1)
        self.assertEqual(MessageLog.query.filter_by(campaign_id=self.campaign.id, channel="WhatsApp").count(), 1)
        self.assertEqual(MessageLog.query.filter_by(campaign_id=self.campaign.id, channel="Email").count(), 1)



if __name__ == "__main__":
    unittest.main()
