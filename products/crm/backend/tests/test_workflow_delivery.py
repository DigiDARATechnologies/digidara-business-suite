import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-workflow-delivery-secret-key-long"
os.environ["JWT_SECRET_KEY"] = "test-workflow-delivery-jwt-key-long"

from app import create_app
from extensions import db
from models import Lead, MessageLog, Tenant, User
from services.workflow_service import execute_action


class WorkflowDeliveryTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Tenant", slug="tenant", status="active"))
        db.session.flush()
        self.admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        self.staff = User(name="Assigned Staff", email="staff@example.com", phone="9876543210", role="staff", is_active=1, tenant_id=1)
        self.admin.set_password("Admin@1234")
        self.staff.set_password("Staff@1234")
        db.session.add_all([self.admin, self.staff])
        db.session.flush()
        self.lead = Lead(name="Lead Person", phone="9000000001", email="lead@example.com", service="CRM", status="qualified", assigned_to=self.staff.id, tenant_id=1)
        db.session.add(self.lead)
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    @patch("services.workflow_service.send_communication_email_copy")
    @patch("services.workflow_service.send_whatsapp")
    def test_whatsapp_action_can_notify_the_assigned_employee(self, sender, email_copy):
        sender.return_value = {"ok": True, "recipient_phone": "919876543210"}

        result = execute_action(
            {"type": "send_whatsapp", "target": "assignee", "template": "Lead {name} is now {status}"},
            self.lead,
            self.admin,
        )
        db.session.flush()

        self.assertEqual(result, "WhatsApp sent to Assigned Staff")
        sender.assert_called_once_with("9876543210", "Lead Lead Person is now qualified", tenant_id=1)
        email_copy.assert_called_once()
        log = MessageLog.query.one()
        self.assertEqual((log.recipient_type, log.recipient_id, log.recipient_name), ("employee", self.staff.id, "Assigned Staff"))

    @patch("services.workflow_service.send_communication_email_copy")
    @patch("services.workflow_service.send_whatsapp", return_value={"ok": False, "skipped": True, "error": "WhatsApp is not configured"})
    def test_skipped_whatsapp_is_recorded_as_a_workflow_error(self, _sender, _email_copy):
        with self.assertRaisesRegex(ValueError, "not configured"):
            execute_action(
                {"type": "send_whatsapp", "target": "lead", "template": "Hello {name}"},
                self.lead,
                self.admin,
            )


if __name__ == "__main__":
    unittest.main()
