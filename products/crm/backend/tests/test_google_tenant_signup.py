import datetime
import os
import re
import unittest
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-google-signup-secret"
os.environ["JWT_SECRET_KEY"] = "test-google-signup-jwt-secret"

from app import create_app
from extensions import db
from models import AuthSession, CompanySettings, OAuthSignupTransaction, Tenant, User, UserIdentity


class GoogleTenantSignupTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            GOOGLE_OIDC_ENABLED=True,
            GOOGLE_TENANT_SIGNUP_ENABLED=True,
            GOOGLE_OIDC_CLIENT_ID="test-client.apps.googleusercontent.com",
            GOOGLE_OIDC_CLIENT_SECRET="test-client-secret",
            GOOGLE_OIDC_REDIRECT_URI="http://localhost:5002/api/auth/google/callback",
            GOOGLE_OIDC_STATE_TTL_SECONDS=300,
            CRM_FRONTEND_URL="http://localhost:5173",
            JWT_COOKIE_SECURE=False,
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def start(self, name="Viyan Technologies"):
        response = self.client.post("/api/auth/google/signup/start", json={"organization_name": name, "accepted_terms": True})
        self.assertEqual(200, response.status_code)
        url = response.get_json()["authorization_url"]
        state = parse_qs(urlparse(url).query)["state"][0]
        transaction = OAuthSignupTransaction.query.one()
        return state, transaction

    def claims(self, transaction, **overrides):
        now = datetime.datetime.now(datetime.timezone.utc).timestamp()
        data = {
            "iss": "https://accounts.google.com",
            "aud": self.app.config["GOOGLE_OIDC_CLIENT_ID"],
            "sub": "new-owner-google-subject",
            "email": "owner@example.com",
            "email_verified": True,
            "name": "New Owner",
            "nonce": transaction.nonce,
            "iat": now,
            "exp": now + 300,
        }
        data.update(overrides)
        return data

    def callback(self, state, claims):
        with patch("routes.auth.google_exchange_code", return_value="signed-id-token"), patch(
            "routes.auth.google_verify_id_token", return_value=claims
        ):
            return self.client.get("/api/auth/google/callback", query_string={"state": state, "code": "code"})

    def test_signup_creates_isolated_tenant_admin_identity_settings_and_session(self):
        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction))

        self.assertEqual(302, response.status_code)
        self.assertEqual("http://localhost:5173/dashboard", response.location)
        tenant = Tenant.query.one()
        self.assertEqual("Viyan Technologies", tenant.name)
        self.assertRegex(tenant.slug, r"^viyan-technologies-[a-f0-9]{8}$")
        user = User.query.one()
        self.assertEqual(tenant.id, user.tenant_id)
        self.assertEqual("admin", user.role)
        self.assertFalse(user.otp_enabled)
        self.assertEqual("google", user.signup_method)
        self.assertIsNotNone(user.terms_accepted_at)
        self.assertEqual("owner@example.com", UserIdentity.query.one().provider_email)
        self.assertEqual("Viyan Technologies", CompanySettings.query.one().company_name)
        self.assertEqual(1, AuthSession.query.count())
        self.assertIsNotNone(self.client.get_cookie("access_token_cookie", path="/api"))

    def test_signup_state_is_single_use(self):
        state, transaction = self.start()
        claims = self.claims(transaction)
        self.callback(state, claims)
        replay = self.callback(state, claims)
        self.assertIn("auth_error=google_auth_failed", replay.location)
        self.assertEqual(1, Tenant.query.count())

    def test_signup_rejects_invalid_company_name_and_tampered_identity(self):
        invalid = self.client.post("/api/auth/google/signup/start", json={"organization_name": " ", "accepted_terms": True})
        self.assertEqual(400, invalid.status_code)

        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction, nonce="wrong"))
        self.assertIn("auth_error=google_auth_failed", response.location)
        self.assertEqual(0, Tenant.query.count())

    def test_signup_status_and_disabled_flag(self):
        self.assertTrue(self.client.get("/api/auth/google/signup/status").get_json()["enabled"])
        self.app.config["GOOGLE_TENANT_SIGNUP_ENABLED"] = False
        self.assertFalse(self.client.get("/api/auth/google/signup/status").get_json()["enabled"])
        response = self.client.post("/api/auth/google/signup/start", json={"organization_name": "Acme", "accepted_terms": True})
        self.assertEqual(503, response.status_code)

    def test_signup_requires_consent(self):
        response = self.client.post("/api/auth/google/signup/start", json={"organization_name": "Acme"})
        self.assertEqual(400, response.status_code)
        self.assertIn("Terms of Service", response.get_json()["message"])

    def test_signup_rejects_existing_email_without_creating_another_role_or_tenant(self):
        existing_tenant = Tenant(name="Existing", slug="existing", status="active")
        db.session.add(existing_tenant)
        db.session.flush()
        existing_user = User(tenant_id=existing_tenant.id, name="Existing Staff", email="owner@example.com", role="staff")
        existing_user.set_password("not-used")
        db.session.add(existing_user)
        db.session.commit()

        state, transaction = self.start("Another Company")
        response = self.callback(state, self.claims(transaction))

        self.assertIn("auth_error=account_already_exists", response.location)
        self.assertEqual(1, User.query.count())
        self.assertEqual(1, Tenant.query.count())
        self.assertEqual(0, UserIdentity.query.count())


if __name__ == "__main__":
    unittest.main()
