import datetime
import os
import unittest
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-google-signup-secret-at-least-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-google-signup-jwt-at-least-32-bytes"

from app import create_app
from extensions import db
from models import (
    AIFollowUpTemplate, CompanySettings, GoogleSignupOwner,
    GoogleSignupTransaction, Lead, Role, Tenant, User, UserIdentity,
)
from routes.utils import tenant_context
from services.email_service import email_credentials
from services.whatsapp_service import whatsapp_credentials


class GoogleSignupTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True, GOOGLE_OIDC_ENABLED=True, GOOGLE_TENANT_SIGNUP_ENABLED=True,
            GOOGLE_OIDC_CLIENT_ID="test-client.apps.googleusercontent.com",
            GOOGLE_OIDC_CLIENT_SECRET="test-client-secret",
            GOOGLE_OIDC_REDIRECT_URI="http://localhost:5002/api/auth/google/callback",
            CRM_FRONTEND_URL="http://localhost:5173", JWT_COOKIE_SECURE=False,
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Existing Company", slug="existing", status="active"))
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def start(self, name="Fresh Company"):
        response = self.client.post("/api/auth/google/signup/start", json={"company_name": name})
        self.assertEqual(response.status_code, 200)
        url = response.get_json()["authorization_url"]
        state = parse_qs(urlparse(url).query)["state"][0]
        from routes.auth import state_digest
        transaction = GoogleSignupTransaction.query.filter_by(state_hash=state_digest(state)).one()
        return state, transaction

    def claims(self, transaction, **overrides):
        now = datetime.datetime.now(datetime.timezone.utc).timestamp()
        claims = {
            "iss": "https://accounts.google.com", "aud": self.app.config["GOOGLE_OIDC_CLIENT_ID"],
            "sub": "new-owner-subject", "email": "owner@gmail.com", "email_verified": True,
            "name": "New Owner", "nonce": transaction.nonce, "iat": now, "exp": now + 300,
        }
        claims.update(overrides)
        return claims

    def callback(self, state, claims):
        with patch("routes.auth.google_exchange_code", return_value="signed-token"), patch(
            "routes.auth.google_verify_id_token", return_value=claims,
        ):
            return self.client.get("/api/auth/google/callback", query_string={"state": state, "code": "code"})

    def test_signup_creates_clean_tenant_first_admin_and_session(self):
        db.session.add(Lead(tenant_id=1, name="Legacy lead", phone="9000000000", service="Legacy service"))
        db.session.commit()
        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "http://localhost:5173/dashboard")
        tenant = Tenant.query.filter(Tenant.id != 1).one()
        owner = User.query.filter_by(tenant_id=tenant.id).one()
        self.assertEqual(owner.email, "owner@gmail.com")
        self.assertEqual(owner.role, "admin")
        self.assertEqual(UserIdentity.query.filter_by(tenant_id=tenant.id).one().provider_subject, "new-owner-subject")
        self.assertEqual(GoogleSignupOwner.query.one().tenant_id, tenant.id)
        self.assertEqual(Role.query.filter_by(tenant_id=tenant.id).count(), 2)
        settings = CompanySettings.query.filter_by(tenant_id=tenant.id).one()
        self.assertEqual(settings.company_name, "Fresh Company")
        self.assertEqual(settings.website, "")
        self.assertEqual(Lead.query.filter_by(tenant_id=tenant.id).count(), 0)
        lead_response = self.client.get("/api/leads")
        self.assertEqual(lead_response.status_code, 200)
        self.assertEqual(lead_response.get_json()["total"], 0)
        self.assertEqual(AIFollowUpTemplate.query.filter_by(tenant_id=tenant.id).count(), 20)
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json()["tenant_id"], tenant.id)
        self.assertEqual(me.get_json()["tenant"]["slug"], tenant.slug)
        self.assertEqual(me.get_json()["tenant"]["name"], "Fresh Company")
        self.assertTrue(me.get_json()["permissions"]["employees"]["create"])

        self.app.config.update(WHATSAPP_ACCESS_TOKEN="legacy-whatsapp", WHATSAPP_PHONE_NUMBER_ID="legacy-phone", SMTP_USER="legacy@example.com", SMTP_PASS="legacy-password")
        with tenant_context(tenant.id):
            token, phone_id, _ = whatsapp_credentials()
            _host, mail_user, mail_password, _port, _tls = email_credentials()
        self.assertFalse(token)
        self.assertFalse(phone_id)
        self.assertFalse(mail_user)
        self.assertFalse(mail_password)

    def test_invited_email_does_not_create_another_tenant(self):
        invited = User(tenant_id=1, name="Invited", email="owner@gmail.com", role="staff", is_active=1)
        invited.set_password("random-password")
        db.session.add(invited)
        db.session.commit()
        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction))
        self.assertIn("auth_error=google_account_exists", response.location)
        self.assertEqual(Tenant.query.count(), 1)
        self.assertEqual(GoogleSignupOwner.query.count(), 0)

    def test_callback_is_single_use_and_duplicate_owner_is_rejected(self):
        state, transaction = self.start()
        claims = self.claims(transaction)
        self.callback(state, claims)
        replay = self.callback(state, claims)
        self.assertIn("auth_error=google_auth_failed", replay.location)
        self.assertEqual(Tenant.query.count(), 2)

        second_state, second_transaction = self.start("Another Company")
        duplicate = self.callback(second_state, self.claims(second_transaction))
        self.assertIn("auth_error=google_account_exists", duplicate.location)
        self.assertEqual(Tenant.query.count(), 2)

    def test_each_new_google_owner_gets_a_separate_empty_tenant(self):
        first_state, first_transaction = self.start("Company Two")
        self.callback(first_state, self.claims(first_transaction))
        first_tenant = Tenant.query.filter(Tenant.id != 1).one()
        db.session.add(Lead(tenant_id=first_tenant.id, name="Private lead", phone="9111111111", service="Course"))
        db.session.commit()

        second_state, second_transaction = self.start("Company Three")
        self.callback(second_state, self.claims(
            second_transaction, sub="second-owner-subject", email="second@gmail.com",
        ))
        second_tenant = Tenant.query.filter(Tenant.id.notin_([1, first_tenant.id])).one()
        self.assertNotEqual(first_tenant.slug, second_tenant.slug)
        self.assertEqual(User.query.filter_by(tenant_id=second_tenant.id).one().email, "second@gmail.com")
        self.assertEqual(Lead.query.filter_by(tenant_id=second_tenant.id).count(), 0)
        response = self.client.get("/api/leads")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["total"], 0)

    def test_new_tenant_cannot_read_or_import_legacy_external_contacts(self):
        state, transaction = self.start()
        self.callback(state, self.claims(transaction))
        csrf_cookie = self.client.get_cookie("csrf_access_token")
        self.assertIsNotNone(csrf_cookie)
        headers = {"X-CSRF-TOKEN": csrf_cookie.value}
        with patch("routes.communication.bot_rows") as bot_rows, patch(
            "routes.communication.bot_db_connection"
        ) as bot_connection, patch("routes.external_sources.website_db_connection") as website_connection:
            self.assertEqual(self.client.post("/api/communication/sync-whatsapp-leads", headers=headers).status_code, 403)
            self.assertEqual(self.client.post("/api/external-sources/sync-website-leads", headers=headers).status_code, 403)
            sessions = self.client.get("/api/communication/whatsapp-sessions")
            self.assertEqual(sessions.status_code, 200)
            self.assertEqual(sessions.get_json()["items"], [])
            self.assertEqual(self.client.get("/api/communication/whatsapp-history/9000000000").status_code, 403)
            bot_rows.assert_not_called()
            bot_connection.assert_not_called()
            website_connection.assert_not_called()

    def test_invalid_claims_and_disabled_signup_create_nothing(self):
        state, transaction = self.start()
        bad = self.callback(state, self.claims(transaction, nonce="wrong"))
        self.assertIn("auth_error=google_auth_failed", bad.location)
        self.assertEqual(Tenant.query.count(), 1)

        self.app.config["GOOGLE_TENANT_SIGNUP_ENABLED"] = False
        self.assertFalse(self.client.get("/api/auth/google/signup/status").get_json()["enabled"])
        blocked = self.client.post("/api/auth/google/signup/start", json={"company_name": "No Company"})
        self.assertEqual(blocked.status_code, 503)


if __name__ == "__main__":
    unittest.main()
