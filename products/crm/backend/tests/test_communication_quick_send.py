import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-communication-secret"
os.environ["JWT_SECRET_KEY"] = "test-communication-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Lead, MessageLog, Tenant, User


class CommunicationQuickSendTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            WHATSAPP_LEAD_COMMUNICATION_TEMPLATE_NAME="approved_lead_message",
            WHATSAPP_TEMPLATE_LANGUAGE="en",
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()

        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        admin.set_password("Password@123")
        db.session.add(admin)
        db.session.flush()
        self.lead = Lead(
            name="Test Lead",
            phone="9000000000",
            email="lead@example.com",
            service="AI Training",
            lead_category="course",
            course_name="AI Training",
            source="website",
            status="new",
            assigned_to=admin.id,
            tenant_id=1,
        )
        db.session.add(self.lead)
        db.session.commit()

        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(admin.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    @patch("services.communication_email_service.send_email", return_value={"ok": True})
    @patch("routes.communication.send_whatsapp_template")
    def test_lead_whatsapp_uses_approved_template(self, send_template, send_email_copy):
        send_template.return_value = {
            "ok": True,
            "data": {"messages": [{"id": "wamid.quick-send"}]},
            "transport": "template",
        }

        response = self.client.post(
            "/api/communication/quick-send",
            json={
                "recipient_type": "lead",
                "recipient_id": self.lead.id,
                "channel": "WhatsApp",
                "message_body": "We can arrange a call tomorrow.",
            },
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 201)
        send_template.assert_called_once_with(
            self.lead.phone,
            "approved_lead_message",
            "en",
            [self.lead.name, self.lead.service, "We can arrange a call tomorrow."],
        )
        log = MessageLog.query.filter_by(channel="WhatsApp").one()
        self.assertEqual(log.status, "sent")
        self.assertEqual(log.template_used, "approved_lead_message")
        self.assertEqual(log.provider_message_id, "wamid.quick-send")
        email_log = MessageLog.query.filter_by(channel="Email").one()
        self.assertEqual(email_log.status, "sent")
        send_email_copy.assert_called_once()
        self.assertEqual(send_email_copy.call_args.kwargs["tenant_id"], self.lead.tenant_id)

    @patch("routes.communication.send_email")
    def test_lead_email_uses_entered_subject(self, send_email):
        send_email.return_value = {"ok": True}

        response = self.client.post(
            "/api/communication/quick-send",
            json={
                "recipient_type": "lead",
                "recipient_id": self.lead.id,
                "channel": "Email",
                "subject": "Your AI Training enquiry",
                "message_body": "Hello\nHere are the next steps.",
            },
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 201)
        send_email.assert_called_once_with(
            self.lead.email,
            "Your AI Training enquiry",
            "<p>Hello<br>Here are the next steps.</p>",
        )
        self.assertEqual(MessageLog.query.one().status, "sent")

    @patch("services.communication_email_service.send_email", return_value={"ok": True})
    @patch("routes.communication.send_whatsapp_template")
    def test_provider_failure_is_returned_to_the_ui_and_logged(self, send_template, _send_email_copy):
        send_template.return_value = {"ok": False, "error": "Template is not approved", "status_code": 400}

        response = self.client.post(
            "/api/communication/quick-send",
            json={
                "recipient_type": "lead",
                "recipient_id": self.lead.id,
                "channel": "WhatsApp",
                "message_body": "Follow-up message",
            },
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.get_json()["message"], "Template is not approved")
        log = MessageLog.query.filter_by(channel="WhatsApp").one()
        self.assertEqual(log.status, "failed")
        self.assertEqual(log.error_message, "Template is not approved")
        self.assertEqual(MessageLog.query.filter_by(channel="Email", status="sent").count(), 1)

    @patch("routes.communication.send_whatsapp_template")
    def test_opted_out_lead_is_not_contacted(self, send_template):
        self.lead.opted_out = True
        db.session.commit()

        response = self.client.post(
            "/api/communication/quick-send",
            json={
                "recipient_type": "lead",
                "recipient_id": self.lead.id,
                "channel": "WhatsApp",
                "message_body": "Follow-up message",
            },
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 409)
        send_template.assert_not_called()
        self.assertEqual(MessageLog.query.count(), 0)

    def test_message_log_can_filter_customer_history_to_whatsapp(self):
        db.session.add_all([
            MessageLog(
                recipient_type="customer",
                recipient_id=10,
                recipient_name="Test Customer",
                channel="WhatsApp",
                status="sent",
                tenant_id=1,
            ),
            MessageLog(
                recipient_type="customer",
                recipient_id=10,
                recipient_name="Test Customer",
                channel="Email",
                status="skipped",
                tenant_id=1,
            ),
        ])
        db.session.commit()

        response = self.client.get(
            "/api/communication/message-log?recipient_type=customer&channel=WhatsApp",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()), 1)
        self.assertEqual(response.get_json()[0]["channel"], "WhatsApp")

    def test_message_log_rejects_unknown_channel(self):
        response = self.client.get(
            "/api/communication/message-log?channel=SMS",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["message"], "Channel must be WhatsApp or Email")


if __name__ == "__main__":
    unittest.main()
