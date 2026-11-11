import datetime
import hashlib
import os
import unittest
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from sqlalchemy.exc import IntegrityError

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-google-secret"
os.environ["JWT_SECRET_KEY"] = "test-google-jwt-secret"

from app import create_app
from extensions import db
from models import AccountToken, AuthSession, OAuthLoginTransaction, Tenant, User, UserIdentity
from routes.account import issue_account_token


class GoogleOidcLoginTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            GOOGLE_OIDC_ENABLED=True,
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
        db.session.add_all([
            Tenant(id=1, name="Acme", slug="acme", status="active"),
            Tenant(id=2, name="Beta", slug="beta", status="active"),
        ])
        db.session.commit()
        self.acme_user = self.add_user(1, "member@example.com", "employee")
        self.beta_user = self.add_user(2, "beta.member@example.com", "admin")
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def add_user(self, tenant_id, email, role="employee", active=1):
        user = User(
            tenant_id=tenant_id,
            name=f"User {tenant_id}",
            email=email,
            role=role,
            is_active=active,
            otp_enabled=0,
        )
        user.set_password("not-used-for-google")
        db.session.add(user)
        db.session.commit()
        return user

    def start(self, slug="acme", return_to="/dashboard"):
        response = self.client.get(
            "/api/auth/google/start",
            query_string={"tenant_slug": slug, "return_to": return_to},
        )
        self.assertEqual(302, response.status_code)
        query = parse_qs(urlparse(response.location).query)
        state = query["state"][0]
        transaction = OAuthLoginTransaction.query.order_by(OAuthLoginTransaction.created_at.desc()).first()
        return state, transaction

    def start_discovery(self, return_to="/dashboard"):
        response = self.client.get(
            "/api/auth/google/start",
            query_string={"return_to": return_to},
        )
        self.assertEqual(302, response.status_code)
        query = parse_qs(urlparse(response.location).query)
        state = query["state"][0]
        transaction = OAuthLoginTransaction.query.order_by(OAuthLoginTransaction.created_at.desc()).first()
        self.assertIsNone(transaction.tenant_id)
        return state, transaction

    def claims(self, transaction, **overrides):
        now = datetime.datetime.now(datetime.timezone.utc).timestamp()
        data = {
            "iss": "https://accounts.google.com",
            "aud": self.app.config["GOOGLE_OIDC_CLIENT_ID"],
            "sub": "google-subject-1",
            "email": "member@example.com",
            "email_verified": True,
            "name": "Vinitha Karthik",
            "picture": "https://lh3.googleusercontent.com/a/test-profile-photo",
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
            return self.client.get(
                "/api/auth/google/callback",
                query_string={"state": state, "code": "one-time-code"},
            )

    def test_valid_invited_user_links_identity_and_creates_cookie_session(self):
        self.acme_user.email_verification_required = True
        verification_token = issue_account_token(self.acme_user, "verify", 30)
        db.session.commit()
        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction))

        self.assertEqual(302, response.status_code)
        self.assertEqual("http://localhost:5173/dashboard", response.location)
        self.assertIsNotNone(self.client.get_cookie("access_token_cookie", path="/api"))
        self.assertIsNotNone(self.client.get_cookie("refresh_token_cookie", path="/api/auth"))
        identity = UserIdentity.query.one()
        self.assertEqual(self.acme_user.id, identity.user_id)
        self.assertEqual(1, identity.tenant_id)
        self.assertEqual("google-subject-1", identity.provider_subject)
        self.assertEqual("https://lh3.googleusercontent.com/a/test-profile-photo", self.acme_user.avatar_url)
        self.assertIsNotNone(self.acme_user.email_verified_at)
        self.assertFalse(self.acme_user.email_verification_required)
        token_hash = hashlib.sha256(verification_token.encode()).hexdigest()
        self.assertIsNotNone(AccountToken.query.filter_by(token_hash=token_hash).one().consumed_at)
        self.assertEqual(1, AuthSession.query.count())

    def test_google_profile_photo_is_synced_without_replacing_a_manual_upload(self):
        self.acme_user.avatar_url = "data:image/png;base64,manual-photo"
        db.session.commit()
        state, transaction = self.start()

        self.callback(state, self.claims(transaction))

        self.assertEqual("data:image/png;base64,manual-photo", self.acme_user.avatar_url)

    def test_untrusted_google_picture_url_is_ignored(self):
        state, transaction = self.start()

        self.callback(state, self.claims(transaction, picture="https://attacker.example/profile.svg"))

        self.assertIsNone(self.acme_user.avatar_url)

    def test_returning_identity_reuses_user_and_does_not_duplicate_link(self):
        state, transaction = self.start()
        self.callback(state, self.claims(transaction))
        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction))
        self.assertEqual(302, response.status_code)
        self.assertEqual(1, UserIdentity.query.count())
        self.assertEqual(2, User.query.count())

    def test_unknown_user_is_not_created_or_promoted(self):
        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction, email="unknown@example.com", sub="unknown"))
        self.assertIn("auth_error=google_account_not_invited", response.location)
        self.assertEqual(2, User.query.count())
        self.assertEqual(0, UserIdentity.query.count())

    def test_inactive_user_and_tenant_are_rejected(self):
        self.acme_user.is_active = 0
        db.session.commit()
        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction))
        self.assertIn("auth_error=account_inactive", response.location)

        self.acme_user.is_active = 1
        Tenant.query.get(1).status = "suspended"
        db.session.commit()
        transaction = OAuthLoginTransaction(
            id="inactive-tenant-tx", tenant_id=1, provider="google",
            state_hash=__import__("hashlib").sha256(b"inactive-state").hexdigest(),
            nonce="inactive-nonce", return_path="/dashboard",
            expires_at=datetime.datetime.utcnow() + datetime.timedelta(minutes=5),
        )
        db.session.add(transaction)
        db.session.commit()
        response = self.callback("inactive-state", self.claims(transaction))
        self.assertIn("auth_error=tenant_unavailable", response.location)

    def test_invalid_expired_and_reused_state_are_rejected(self):
        response = self.client.get("/api/auth/google/callback", query_string={"state": "bad", "code": "x"})
        self.assertIn("auth_error=google_auth_failed", response.location)

        state, transaction = self.start()
        transaction.expires_at = datetime.datetime.utcnow() - datetime.timedelta(seconds=1)
        db.session.commit()
        response = self.callback(state, self.claims(transaction))
        self.assertIn("auth_error=google_auth_failed", response.location)

        state, transaction = self.start()
        claims = self.claims(transaction)
        self.callback(state, claims)
        response = self.callback(state, claims)
        self.assertIn("/login?auth_error=google_auth_failed", response.location)

    def test_required_claim_validation_rejects_tampering(self):
        cases = [
            {"nonce": "wrong"},
            {"iss": "https://attacker.example"},
            {"aud": "another-client"},
            {"exp": 1},
            {"email_verified": False},
            {"sub": ""},
        ]
        for overrides in cases:
            with self.subTest(overrides=overrides):
                state, transaction = self.start()
                response = self.callback(state, self.claims(transaction, **overrides))
                self.assertIn("auth_error=google_auth_failed", response.location)

    def test_google_denial_is_safe_and_contains_no_tokens(self):
        state, _transaction = self.start()
        response = self.client.get(
            "/api/auth/google/callback",
            query_string={"state": state, "error": "access_denied"},
        )
        self.assertIn("auth_error=google_cancelled", response.location)
        self.assertNotIn("token", response.location.lower())
        self.assertNotIn("code", response.location.lower())

    def test_selected_tenant_uses_its_own_unique_account(self):
        state, transaction = self.start("beta")
        response = self.callback(state, self.claims(transaction, email="beta.member@example.com"))
        identity = UserIdentity.query.one()
        self.assertEqual(2, identity.tenant_id)
        self.assertEqual(self.beta_user.id, identity.user_id)
        self.assertEqual("admin", identity.user.role)
        self.assertEqual("http://localhost:5173/dashboard", response.location)

    def test_company_is_discovered_from_existing_google_identity(self):
        db.session.add(UserIdentity(
            tenant_id=2, user_id=self.beta_user.id, provider="google",
            issuer="https://accounts.google.com", provider_subject="google-subject-1",
            provider_email="beta.member@example.com", email_verified=1,
        ))
        db.session.commit()

        state, transaction = self.start_discovery()
        response = self.callback(state, self.claims(transaction, email="beta.member@example.com"))

        self.assertEqual("http://localhost:5173/dashboard", response.location)
        session = AuthSession.query.one()
        self.assertEqual(self.beta_user.id, session.user_id)

    def test_first_google_login_discovers_unique_company_by_verified_email(self):
        unique_user = self.add_user(2, "unique@example.com", "employee")
        state, transaction = self.start_discovery()
        response = self.callback(
            state,
            self.claims(transaction, email="unique@example.com", sub="unique-google-subject"),
        )

        self.assertEqual("http://localhost:5173/dashboard", response.location)
        identity = UserIdentity.query.one()
        self.assertEqual(unique_user.id, identity.user_id)
        self.assertEqual(2, identity.tenant_id)

    def test_same_email_cannot_be_added_to_a_second_company(self):
        duplicate = User(tenant_id=2, name="Duplicate", email="member@example.com", role="admin")
        duplicate.set_password("not-used")
        db.session.add(duplicate)
        with self.assertRaises(IntegrityError):
            db.session.commit()
        db.session.rollback()

    def test_callback_tenant_parameter_cannot_override_state_tenant(self):
        state, transaction = self.start("acme")
        claims = self.claims(transaction)
        with patch("routes.auth.google_exchange_code", return_value="signed"), patch(
            "routes.auth.google_verify_id_token", return_value=claims
        ):
            self.client.get(
                "/api/auth/google/callback",
                query_string={"state": state, "code": "code", "tenant_slug": "beta"},
            )
        self.assertEqual(1, UserIdentity.query.one().tenant_id)

    def test_identity_conflict_is_rejected(self):
        other = self.add_user(1, "other@example.com")
        db.session.add(UserIdentity(
            tenant_id=1, user_id=other.id, provider="google",
            issuer="https://accounts.google.com", provider_subject="google-subject-1",
            provider_email="other@example.com", email_verified=1,
        ))
        db.session.commit()
        state, transaction = self.start()
        response = self.callback(state, self.claims(transaction))
        self.assertIn("auth_error=google_identity_conflict", response.location)
        self.assertEqual(0, AuthSession.query.count())

    def test_open_redirect_is_replaced_with_dashboard(self):
        for unsafe in ("https://evil.example", "//evil.example", "/leads", "/\\evil.example"):
            with self.subTest(return_to=unsafe):
                _state, transaction = self.start(return_to=unsafe)
                self.assertEqual("/dashboard", transaction.return_path)

    def test_status_and_disabled_configuration_are_controlled(self):
        discovery_status = self.client.get("/api/auth/google/status").get_json()
        self.assertTrue(discovery_status["enabled"])
        self.assertIsNone(discovery_status["tenant"])

        status = self.client.get("/api/auth/google/status", query_string={"tenant_slug": "acme"}).get_json()
        self.assertTrue(status["enabled"])
        self.assertEqual("Acme", status["tenant"]["name"])

        self.app.config["GOOGLE_OIDC_ENABLED"] = False
        status = self.client.get("/api/auth/google/status", query_string={"tenant_slug": "acme"}).get_json()
        self.assertFalse(status["enabled"])
        response = self.client.get("/api/auth/google/start", query_string={"tenant_slug": "acme"})
        self.assertIn("auth_error=google_unavailable", response.location)


if __name__ == "__main__":
    unittest.main()
