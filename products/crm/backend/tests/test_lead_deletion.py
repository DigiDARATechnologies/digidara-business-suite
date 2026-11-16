import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-lead-delete-secret"
os.environ["JWT_SECRET_KEY"] = "test-lead-delete-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import (
    AIFollowUpHistory, AIFollowUpPromptLog, Campaign, CampaignRecipient,
    CommunicationSummary, Customer, CustomerDocument, CustomerNote, Lead, MessageLog, Student,
    Tenant, User,
)


class LeadDeletionTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()
        self.admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin.set_password("Admin@1234")
        db.session.add(self.admin)
        db.session.commit()
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_bulk_delete_removes_dependent_records_and_preserves_audit_references(self):
        lead = Lead(name="Converted Lead", phone="9000000701", service="Course", status="won", tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        customer = Customer(lead_id=lead.id, name=lead.name, phone=lead.phone, service=lead.service, tenant_id=1)
        campaign = Campaign(name="Lead campaign", channel="email", audience="leads", message_body="Hello", tenant_id=1)
        student = Student(name=lead.name, phone=lead.phone, lead_id=lead.id, tenant_id=1)
        followup = AIFollowUpHistory(lead_id=lead.id, status="sent", idempotency_key="delete-test-followup", tenant_id=1)
        db.session.add_all([customer, campaign, student, followup])
        db.session.flush()
        db.session.add_all([
            CustomerNote(customer_id=customer.id, note="Private note", tenant_id=1),
            CustomerDocument(customer_id=customer.id, file_name="note.txt", content_base64="dGVzdA==", tenant_id=1),
            CampaignRecipient(campaign_id=campaign.id, lead_id=lead.id, customer_id=customer.id, normalized_phone="919000000701", tenant_id=1),
            AIFollowUpPromptLog(followup_id=followup.id, lead_id=lead.id, prompt="Follow up", tenant_id=1),
            MessageLog(recipient_type="lead", recipient_id=lead.id, followup_id=followup.id, channel="WhatsApp", tenant_id=1),
        ])
        db.session.commit()
        lead_id, customer_id, student_id = lead.id, customer.id, student.id

        response = self.client.post(
            "/api/leads/bulk", json={"ids": [lead_id], "action": "delete"}, headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["deleted"], 1)
        self.assertIsNone(db.session.get(Lead, lead_id))
        self.assertIsNone(db.session.get(Customer, customer_id))
        self.assertEqual(CustomerNote.query.count(), 0)
        self.assertEqual(CustomerDocument.query.count(), 0)
        self.assertEqual(AIFollowUpHistory.query.count(), 0)
        self.assertEqual(AIFollowUpPromptLog.query.count(), 0)
        self.assertEqual(MessageLog.query.count(), 0)
        self.assertIsNone(db.session.get(Student, student_id).lead_id)
        recipient = CampaignRecipient.query.one()
        self.assertIsNone(recipient.lead_id)
        self.assertIsNone(recipient.customer_id)

    def test_single_delete_uses_the_same_dependency_cleanup(self):
        lead = Lead(name="Single Delete", phone="9000000702", service="Project", tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        customer = Customer(lead_id=lead.id, name=lead.name, phone=lead.phone, service=lead.service, tenant_id=1)
        db.session.add(customer)
        db.session.commit()
        lead_id, customer_id = lead.id, customer.id

        response = self.client.delete(f"/api/leads/{lead_id}", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(db.session.get(Lead, lead_id))
        self.assertIsNone(db.session.get(Customer, customer_id))

    def test_moving_won_lead_to_new_removes_customer_and_preserves_communication(self):
        lead = Lead(name="Reopened Lead", phone="9000000703", service="Course", status="won", tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        customer = Customer(lead_id=lead.id, name=lead.name, phone=lead.phone, service=lead.service, tenant_id=1)
        campaign = Campaign(name="Customer campaign", channel="email", audience="customers", message_body="Hello", tenant_id=1)
        db.session.add_all([customer, campaign])
        db.session.flush()
        db.session.add_all([
            CustomerNote(customer_id=customer.id, note="Customer-only note", tenant_id=1),
            CustomerDocument(customer_id=customer.id, file_name="customer.txt", content_base64="dGVzdA==", tenant_id=1),
            MessageLog(recipient_type="customer", recipient_id=customer.id, channel="Email", message_body="History", tenant_id=1),
            CommunicationSummary(recipient_type="customer", recipient_id=customer.id, recipient_name=customer.name, summary_text="History", tenant_id=1),
            CampaignRecipient(campaign_id=campaign.id, customer_id=customer.id, normalized_phone="919000000703", tenant_id=1),
        ])
        db.session.commit()
        lead_id, customer_id = lead.id, customer.id

        response = self.client.put(f"/api/leads/{lead_id}", json={"status": "new"}, headers=self.headers)

        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(db.session.get(Lead, lead_id).status, "new")
        self.assertIsNone(db.session.get(Customer, customer_id))
        self.assertEqual(CustomerNote.query.count(), 0)
        self.assertEqual(CustomerDocument.query.count(), 0)
        message = MessageLog.query.one()
        summary = CommunicationSummary.query.one()
        recipient = CampaignRecipient.query.one()
        self.assertEqual((message.recipient_type, message.recipient_id), ("lead", lead_id))
        self.assertEqual((summary.recipient_type, summary.recipient_id), ("lead", lead_id))
        self.assertEqual((recipient.lead_id, recipient.customer_id), (lead_id, None))

    def test_bulk_status_change_away_from_won_removes_generated_customer(self):
        lead = Lead(name="Bulk Reopened", phone="9000000704", service="Project", status="won", tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        customer = Customer(lead_id=lead.id, name=lead.name, phone=lead.phone, service=lead.service, tenant_id=1)
        db.session.add(customer)
        db.session.commit()
        lead_id, customer_id = lead.id, customer.id

        response = self.client.post(
            "/api/leads/bulk", json={"ids": [lead_id], "action": "status", "value": "new"}, headers=self.headers,
        )

        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(db.session.get(Lead, lead_id).status, "new")
        self.assertIsNone(db.session.get(Customer, customer_id))

    def test_customer_delete_reopens_lead_and_preserves_communication(self):
        lead = Lead(name="Deleted Customer", phone="9000000705", service="Course", status="won", tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        customer = Customer(lead_id=lead.id, name=lead.name, phone=lead.phone, service=lead.service, tenant_id=1)
        db.session.add(customer)
        db.session.flush()
        db.session.add(MessageLog(
            recipient_type="customer", recipient_id=customer.id, channel="WhatsApp",
            message_body="History", tenant_id=1,
        ))
        db.session.commit()
        lead_id, customer_id = lead.id, customer.id

        response = self.client.delete(f"/api/customers/{customer_id}", headers=self.headers)

        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertIsNone(db.session.get(Customer, customer_id))
        self.assertEqual(db.session.get(Lead, lead_id).status, "qualified")
        message = MessageLog.query.one()
        self.assertEqual((message.recipient_type, message.recipient_id), ("lead", lead_id))


if __name__ == "__main__":
    unittest.main()
