import json
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-onboarding-secret-key-at-least-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-onboarding-jwt-secret-at-least-32-bytes"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import CompanySettings, Lead, Tenant, User


class OnboardingGuideTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Workspace", slug="test-workspace", status="active"))
        db.session.flush()
        self.user = User(
            tenant_id=1,
            name="Owner",
            email="owner@example.com",
            role="admin",
            is_active=1,
            signup_method="email",
        )
        self.user.set_password("Password@123")
        db.session.add(self.user)
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def headers(self):
        return {"Authorization": f"Bearer {create_access_token(identity=str(self.user.id))}"}

    def test_new_user_receives_guide_and_progress_is_persisted(self):
        response = self.client.get("/api/onboarding", headers=self.headers())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["eligible"])
        self.assertFalse(response.get_json()["state"]["welcome_seen"])

        response = self.client.patch("/api/onboarding", json={
            "welcome_seen": True,
            "completed_steps": ["company_profile", "unknown", "company_profile"],
        }, headers=self.headers())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["state"]["completed_steps"], ["company_profile"])
        stored = json.loads(db.session.get(User, self.user.id).onboarding_state_json)
        self.assertEqual(stored["completed_steps"], ["company_profile"])

    def test_existing_user_can_start_guide_without_touching_crm_data(self):
        self.user.onboarding_state_json = None
        db.session.commit()
        response = self.client.get("/api/onboarding", headers=self.headers())
        self.assertFalse(response.get_json()["eligible"])

        response = self.client.patch("/api/onboarding", json={"restart": True}, headers=self.headers())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["eligible"])
        self.assertTrue(response.get_json()["state"]["welcome_seen"])

    def test_invalid_progress_payload_is_rejected(self):
        response = self.client.patch("/api/onboarding", json={"completed_steps": "company_profile"}, headers=self.headers())
        self.assertEqual(response.status_code, 400)

    def test_setup_progress_is_detected_from_workspace_data(self):
        settings = CompanySettings(
            tenant_id=1,
            company_name="Test Workspace",
            email="team@example.com",
            phone="9876543210",
            gmail_address="team@gmail.com",
            gmail_app_password="app-password",
            whatsapp_api_token="token",
            whatsapp_phone_number_id="123456",
            lead_customization_json='{"version":1}',
        )
        staff = User(tenant_id=1, name="Staff", email="staff@example.com", role="employee", is_active=1)
        staff.set_password("Password@123")
        lead = Lead(tenant_id=1, name="First Lead", phone="9876543210", service="CRM")
        db.session.add_all([settings, staff, lead])
        db.session.commit()

        response = self.client.get("/api/onboarding", headers=self.headers())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.get_json()["detected_steps"]), {
            "company_profile", "lead_customization", "first_lead", "email_setup", "whatsapp_setup", "team_setup",
        })


if __name__ == "__main__":
    unittest.main()
