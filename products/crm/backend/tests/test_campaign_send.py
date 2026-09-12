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
from models import Campaign, Lead, MessageLog, User


class CampaignSendTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()

        self.admin = User(
            name="Digidara Admin", login_id="admin", email="admin@digidaratechnologies.com",
            phone="+916369979579", role="admin", is_active=1, otp_enabled=0,
        )
        self.admin.set_password("Admin@1234")
        db.session.add(self.admin)

        self.hot_lead = Lead(name="Hot Lead", phone="+919999900001", email="hot@example.com", service="Course", tag="hot")
        self.cold_lead = Lead(name="Cold Lead", phone="+919999900002", email="cold@example.com", service="Course", tag="cold")
        db.session.add_all([self.hot_lead, self.cold_lead])
        db.session.commit()

        self.campaign = Campaign(
            name="Diwali Promo", channel="Both", audience="Hot leads",
            message_body="Hi {name}, special offer!", created_by=self.admin.id,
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

    @patch("routes.campaigns.send_email")
    @patch("routes.campaigns.send_whatsapp")
    def test_send_calls_real_services_and_records_true_results(self, whatsapp_mock, email_mock):
        whatsapp_mock.return_value = {"ok": True, "data": {}}
        email_mock.return_value = {"ok": True}

        response = self.client.post(f"/api/campaigns/{self.campaign.id}/send", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        whatsapp_mock.assert_called_once_with(self.hot_lead.phone, "Hi Hot Lead, special offer!")
        email_mock.assert_called_once_with(self.hot_lead.email, "Diwali Promo", "<p>Hi Hot Lead, special offer!</p>")

        body = response.get_json()
        self.assertEqual(body["sent_count"], 2)
        self.assertEqual(body["opened_count"], 0)
        self.assertEqual(body["reply_count"], 0)

        logs = MessageLog.query.filter_by(campaign_id=self.campaign.id).all()
        self.assertEqual(len(logs), 2)
        self.assertTrue(all(log.status == "sent" for log in logs))

    @patch("routes.campaigns.send_email")
    @patch("routes.campaigns.send_whatsapp")
    def test_send_records_failed_and_skipped_results_honestly(self, whatsapp_mock, email_mock):
        whatsapp_mock.return_value = {"ok": False, "error": "provider error"}
        email_mock.return_value = {"ok": False, "skipped": True, "error": "not configured"}

        response = self.client.post(f"/api/campaigns/{self.campaign.id}/send", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["sent_count"], 0)

        logs = {log.channel: log.status for log in MessageLog.query.filter_by(campaign_id=self.campaign.id).all()}
        self.assertEqual(logs["WhatsApp"], "failed")
        self.assertEqual(logs["Email"], "skipped")

    @patch("routes.campaigns.send_email")
    @patch("routes.campaigns.send_whatsapp")
    def test_cold_leads_are_not_included_in_a_hot_leads_campaign(self, whatsapp_mock, email_mock):
        whatsapp_mock.return_value = {"ok": True}
        email_mock.return_value = {"ok": True}

        self.client.post(f"/api/campaigns/{self.campaign.id}/send", headers=self.headers)

        sent_numbers = {call.args[0] for call in whatsapp_mock.call_args_list}
        self.assertIn(self.hot_lead.phone, sent_numbers)
        self.assertNotIn(self.cold_lead.phone, sent_numbers)


if __name__ == "__main__":
    unittest.main()
