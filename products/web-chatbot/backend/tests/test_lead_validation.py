import os
import sys
import unittest
import uuid
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

from database import SessionLocal
from main import app
from fakes import LEAD_FIELDS
from models import Agent, Conversation, CrmOutboxEvent, Lead, PasswordResetToken, Tenant, User
from rate_limit import auth_limiter, leads_limiter


class LeadCaptureValidationTests(unittest.TestCase):
    """See '[Web Chatbot] Lead capture accepts invalid name, email, and
    phone values' -- these hit the real configured database (see
    test_session_revocation.py's docstring for why), so created rows are
    cleaned up in tearDown."""

    def setUp(self):
        auth_limiter._buckets.clear()
        leads_limiter._buckets.clear()
        self.client = TestClient(app)
        self.email = f"lead-validation-{uuid.uuid4().hex}@example.com"
        signup = self.client.post(
            "/api/auth/signup",
            json={"business_name": "Lead Validation Co", "email": self.email, "password": "TestPassw0rd!"},
        )
        self.assertEqual(signup.status_code, 201)
        self.headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

        tenant = self.client.get("/api/auth/tenant", headers=self.headers)
        self.assertEqual(tenant.status_code, 200)
        self.widget_key = tenant.json()["widget_key"]

        agent = self.client.post(
            "/api/agents", json={"name": "Test Agent", "channel": "website", "tone": "friendly", "lead_capture_fields": LEAD_FIELDS}, headers=self.headers
        )
        self.assertEqual(agent.status_code, 201)
        self.agent_id = agent.json()["id"]

    def tearDown(self):
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            if user is not None:
                tenant_id = user.tenant_id
                db.query(CrmOutboxEvent).filter(CrmOutboxEvent.tenant_id == tenant_id).delete()
                db.query(Lead).filter(Lead.tenant_id == tenant_id).delete()
                db.query(Conversation).filter(Conversation.tenant_id == tenant_id).delete()
                db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id).delete()
                db.query(Agent).filter(Agent.tenant_id == tenant_id).delete()
                db.delete(user)
                db.flush()
                db.query(Tenant).filter(Tenant.id == tenant_id).delete()
                db.commit()
        finally:
            db.close()

    def _capture(self, answers, visitor_id=None):
        return self.client.post(
            "/api/leads/capture",
            json={
                "agent_id": self.agent_id,
                "widget_key": self.widget_key,
                "visitor_id": visitor_id or f"visitor-{uuid.uuid4().hex}",
                "answers": answers,
            },
            headers={"Origin": "http://localhost"},
        )

    def _lead_count(self) -> int:
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            return len(list(db.scalars(select(Lead).where(Lead.tenant_id == user.tenant_id))))
        finally:
            db.close()

    def test_invalid_email_is_rejected_and_no_lead_is_created(self):
        resp = self._capture({"name": "Ada", "email": "not-an-email", "phone": "919000000001"})
        self.assertEqual(resp.status_code, 422)
        self.assertIn("valid email", resp.json()["detail"])
        self.assertEqual(self._lead_count(), 0)

    def test_invalid_phone_is_rejected_and_no_lead_is_created(self):
        resp = self._capture({"name": "Ada", "email": "ada@example.com", "phone": "letters-only-phone"})
        self.assertEqual(resp.status_code, 422)
        self.assertIn("valid phone", resp.json()["detail"])
        self.assertEqual(self._lead_count(), 0)

    def test_valid_answers_are_accepted_and_phone_is_normalized(self):
        resp = self._capture({"name": "Ada", "email": "ada@example.com", "phone": "+91 900-000-0001"})
        self.assertEqual(resp.status_code, 201)

        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            lead = db.scalar(select(Lead).where(Lead.tenant_id == user.tenant_id))
            self.assertIsNotNone(lead)
            self.assertEqual(lead.email, "ada@example.com")
            self.assertEqual(lead.phone, "+919000000001")  # formatting stripped
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
