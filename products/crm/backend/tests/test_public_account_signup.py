import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-public-signup-secret"
os.environ["JWT_SECRET_KEY"] = "test-public-signup-jwt-secret"

from app import create_app
from extensions import db
from models import AuthSession, CompanySettings, Role, Tenant, User


class PublicAccountSignupTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, JWT_COOKIE_SECURE=False)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def payload(self, **overrides):
        data = {
            "organization_name": "Acme Technologies",
            "full_name": "Priya Sharma",
            "email": "priya@example.com",
            "phone": "+91 98765 43210",
            "password": "StrongPass123!",
            "password_confirmation": "StrongPass123!",
            "accepted_terms": True,
        }
        data.update(overrides)
        return data

    def test_creates_tenant_admin_settings_consent_and_session(self):
        response = self.client.post("/api/auth/signup", json=self.payload())
        self.assertEqual(201, response.status_code)
        tenant = Tenant.query.one()
        user = User.query.one()
        settings = CompanySettings.query.one()
        self.assertEqual("Acme Technologies", tenant.name)
        self.assertEqual(tenant.id, user.tenant_id)
        self.assertEqual("Priya Sharma", user.name)
        self.assertEqual("priya@example.com", user.email)
        self.assertEqual("+919876543210", user.phone)
        self.assertEqual("admin", user.role)
        self.assertEqual("email", user.signup_method)
        self.assertTrue(user.check_password("StrongPass123!"))
        self.assertNotEqual("StrongPass123!", user.password_hash)
        self.assertIsNotNone(user.terms_accepted_at)
        self.assertIsNotNone(user.privacy_accepted_at)
        self.assertEqual("2026-09-29", user.consent_version)
        self.assertEqual("Acme Technologies", settings.company_name)
        self.assertEqual(1, AuthSession.query.count())
        self.assertEqual({"admin", "staff"}, {r.key for r in Role.query.filter_by(tenant_id=tenant.id).all()})
        self.assertIsNotNone(self.client.get_cookie("access_token_cookie", path="/api"))

    def test_rejects_mismatched_password_and_missing_consent(self):
        mismatch = self.client.post("/api/auth/signup", json=self.payload(password_confirmation="Different123!"))
        self.assertEqual(400, mismatch.status_code)
        self.assertEqual(0, Tenant.query.count())
        consent = self.client.post("/api/auth/signup", json=self.payload(accepted_terms=False))
        self.assertEqual(400, consent.status_code)
        self.assertEqual(0, Tenant.query.count())

    def test_rejects_invalid_email_phone_and_short_password(self):
        cases = [
            {"email": "invalid"},
            {"phone": "123"},
            {"password": "short", "password_confirmation": "short"},
        ]
        for values in cases:
            response = self.client.post("/api/auth/signup", json=self.payload(**values))
            self.assertEqual(400, response.status_code)
        self.assertEqual(0, Tenant.query.count())

    def test_rejects_email_that_already_belongs_to_any_role_or_tenant(self):
        first = self.client.post("/api/auth/signup", json=self.payload())
        self.assertEqual(201, first.status_code)

        duplicate = self.client.post(
            "/api/auth/signup",
            json=self.payload(organization_name="Another Company", full_name="Another Role"),
        )

        self.assertEqual(409, duplicate.status_code)
        self.assertIn("already exists", duplicate.get_json()["message"])
        self.assertEqual(1, User.query.count())
        self.assertEqual(1, Tenant.query.count())


if __name__ == "__main__":
    unittest.main()
