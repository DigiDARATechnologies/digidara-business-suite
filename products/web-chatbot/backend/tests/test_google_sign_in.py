import os
import sys
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-0123456789abcdef")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import select

import google_oidc
from database import SessionLocal
from main import app
from models import OAuthLoginCode, OAuthLoginTransaction, Tenant, User, UserIdentity
from rate_limit import auth_limiter

CLIENT_ID = "test-client.apps.googleusercontent.com"
ENV = {
    "GOOGLE_OIDC_ENABLED": "1",
    "GOOGLE_SIGNUP_ENABLED": "1",
    "GOOGLE_CLIENT_ID": CLIENT_ID,
    "GOOGLE_CLIENT_SECRET": "test-secret",
    "GOOGLE_REDIRECT_URI": "https://automation.example.com/api/auth/google/callback",
    "PUBLIC_APP_BASE_URL": "https://automation.example.com",
}
_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class GoogleSignInTests(unittest.TestCase):
    def setUp(self):
        auth_limiter._buckets.clear()
        self.env = mock.patch.dict(os.environ, ENV)
        self.env.start()
        self.key_patch = mock.patch.object(google_oidc, "_signing_key", return_value=_KEY.public_key())
        self.key_patch.start()
        self.client = TestClient(app)
        self.emails: list[str] = []

    def tearDown(self):
        self.key_patch.stop()
        self.env.stop()
        db = SessionLocal()
        try:
            for email in self.emails:
                for user in db.scalars(select(User).where(User.email == email)).all():
                    for model in (UserIdentity, OAuthLoginCode):
                        for row in db.scalars(select(model).where(model.user_id == user.id)).all():
                            db.delete(row)
                    tenant_id = user.tenant_id
                    db.delete(user)
                    db.flush()
                    tenant = db.get(Tenant, tenant_id)
                    if tenant is not None:
                        db.delete(tenant)
            db.commit()
        finally:
            db.close()

    # -- helpers -------------------------------------------------------------
    def _email(self) -> str:
        email = f"g-{uuid.uuid4().hex[:10]}@example.com"
        self.emails.append(email)
        return email

    def _id_token(self, nonce: str, email: str, sub: str, overrides: dict | None = None) -> str:
        now = int(time.time())
        claims = {
            "iss": "https://accounts.google.com",
            "aud": CLIENT_ID,
            "sub": sub,
            "email": email,
            "email_verified": True,
            "name": "Test Person",
            "nonce": nonce,
            "iat": now,
            "exp": now + 600,
        }
        claims.update(overrides or {})
        return jwt.encode(claims, _KEY, algorithm="RS256")

    def _start(self, path="/api/auth/google/start"):
        res = self.client.get(path, follow_redirects=False)
        self.assertEqual(res.status_code, 302, res.text)
        query = parse_qs(urlsplit(res.headers["location"]).query)
        return query["state"][0], query["nonce"][0]

    def _callback(self, state: str, id_token: str):
        with mock.patch.object(google_oidc, "exchange_code", return_value=id_token):
            return self.client.get(
                "/api/auth/google/callback", params={"state": state, "code": "auth-code"}, follow_redirects=False
            )

    def _code_from(self, res) -> str:
        self.assertEqual(res.status_code, 302)
        location = res.headers["location"]
        self.assertTrue(location.startswith("https://automation.example.com/auth/google/complete#code="), location)
        return location.split("#code=", 1)[1]

    def _signup(self, email: str, sub: str, business="Google Biz"):
        state, nonce = self._start(f"/api/auth/google/signup/start?business_name={business}")
        return self._callback(state, self._id_token(nonce, email, sub))

    # -- tests ---------------------------------------------------------------
    def test_status_and_start_are_off_unless_configured(self):
        with mock.patch.dict(os.environ, {"GOOGLE_OIDC_ENABLED": "0"}):
            self.assertEqual(self.client.get("/api/auth/google/status").json(), {"enabled": False, "signup_enabled": False})
            self.assertEqual(self.client.get("/api/auth/google/start", follow_redirects=False).status_code, 404)
        with mock.patch.dict(os.environ, {"GOOGLE_SIGNUP_ENABLED": "0"}):
            res = self.client.get("/api/auth/google/signup/start?business_name=X", follow_redirects=False)
            self.assertEqual(res.status_code, 404)
        self.assertEqual(self.client.get("/api/auth/google/status").json(), {"enabled": True, "signup_enabled": True})

    def test_start_redirects_to_google_and_stores_only_a_state_hash(self):
        res = self.client.get("/api/auth/google/start", follow_redirects=False)
        location = res.headers["location"]
        self.assertTrue(location.startswith("https://accounts.google.com/o/oauth2/v2/auth?"))
        query = parse_qs(urlsplit(location).query)
        self.assertEqual(query["client_id"], [CLIENT_ID])
        self.assertEqual(query["scope"], ["openid email profile"])
        db = SessionLocal()
        try:
            self.assertIsNone(
                db.scalar(select(OAuthLoginTransaction).where(OAuthLoginTransaction.state_hash == query["state"][0]))
            )
        finally:
            db.close()

    def test_signup_creates_business_owner_and_session(self):
        email = self._email()
        code = self._code_from(self._signup(email, "sub-signup"))
        auth = self.client.post("/api/auth/google/exchange", json={"code": code})
        self.assertEqual(auth.status_code, 200, auth.text)
        body = auth.json()
        self.assertEqual(body["email"], email)
        self.assertEqual(body["role"], "owner")
        headers = {"Authorization": f"Bearer {body['access_token']}"}
        self.assertEqual(self.client.get("/api/auth/me", headers=headers).json()["email"], email)
        self.assertEqual(self.client.get("/api/auth/tenant", headers=headers).json()["name"], "Google Biz")
        # One-time code: a replay is refused.
        self.assertEqual(self.client.post("/api/auth/google/exchange", json={"code": code}).status_code, 401)

    def test_google_owner_cannot_log_in_with_a_guessed_password(self):
        email = self._email()
        self._code_from(self._signup(email, "sub-nopw"))
        res = self.client.post("/api/auth/login", json={"email": email, "password": "password123"})
        self.assertEqual(res.status_code, 401)

    def test_login_without_an_account_is_refused(self):
        state, nonce = self._start()
        res = self._callback(state, self._id_token(nonce, self._email(), "sub-unknown"))
        self.assertEqual(res.headers["location"], "https://automation.example.com/login?google_error=no_account")

    def test_login_links_existing_password_account_by_verified_email(self):
        email = self._email()
        signup = self.client.post(
            "/api/auth/signup", json={"business_name": "Pw Biz", "email": email, "password": "long-password-1"}
        )
        self.assertEqual(signup.status_code, 201)
        state, nonce = self._start()
        code = self._code_from(self._callback(state, self._id_token(nonce, email.upper(), "sub-link")))
        auth = self.client.post("/api/auth/google/exchange", json={"code": code}).json()
        self.assertEqual(auth["tenant_id"], signup.json()["tenant_id"])
        # Linked: a later login is found by the Google subject even if the Google email changed.
        state, nonce = self._start()
        code = self._code_from(self._callback(state, self._id_token(nonce, "changed@example.com", "sub-link")))
        self.assertEqual(self.client.post("/api/auth/google/exchange", json={"code": code}).json()["email"], email)

    def test_signup_with_an_existing_account_logs_in_without_a_new_business(self):
        email = self._email()
        self._code_from(self._signup(email, "sub-twice", business="First"))
        code = self._code_from(self._signup(email, "sub-twice", business="Second"))
        headers = {
            "Authorization": "Bearer " + self.client.post("/api/auth/google/exchange", json={"code": code}).json()["access_token"]
        }
        self.assertEqual(self.client.get("/api/auth/tenant", headers=headers).json()["name"], "First")
        db = SessionLocal()
        try:
            self.assertEqual(len(db.scalars(select(User).where(User.email == email)).all()), 1)
        finally:
            db.close()

    def test_bad_tokens_are_rejected(self):
        email = self._email()
        cases = {
            "wrong nonce": {"nonce": "not-the-nonce"},
            "wrong audience": {"aud": "someone-else"},
            "wrong issuer": {"iss": "https://evil.example.com"},
            "unverified email": {"email_verified": False},
            "expired": {"exp": int(time.time()) - 3600, "iat": int(time.time()) - 7200},
        }
        for label, override in cases.items():
            with self.subTest(label):
                state, nonce = self._start("/api/auth/google/signup/start?business_name=Bad")
                res = self._callback(state, self._id_token(nonce, email, "sub-bad", override))
                self.assertEqual(
                    res.headers["location"], "https://automation.example.com/signup?google_error=verification_failed"
                )
        other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        state, nonce = self._start()
        forged = jwt.encode(
            {"iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": "x", "email": email, "email_verified": True,
             "nonce": nonce, "iat": int(time.time()), "exp": int(time.time()) + 600},
            other_key,
            algorithm="RS256",
        )
        self.assertIn("verification_failed", self._callback(state, forged).headers["location"])
        db = SessionLocal()
        try:
            self.assertIsNone(db.scalar(select(User).where(User.email == email)))
        finally:
            db.close()

    def test_state_is_single_use_and_unknown_state_is_refused(self):
        email = self._email()
        state, nonce = self._start("/api/auth/google/signup/start?business_name=Once")
        self._code_from(self._callback(state, self._id_token(nonce, email, "sub-once")))
        again = self._callback(state, self._id_token(nonce, email, "sub-once"))
        self.assertEqual(again.headers["location"], "https://automation.example.com/login?google_error=expired")
        unknown = self._callback("made-up-state", self._id_token(nonce, email, "sub-once"))
        self.assertIn("google_error=expired", unknown.headers["location"])

    def test_user_cancelling_at_google(self):
        state, _ = self._start()
        res = self.client.get(
            "/api/auth/google/callback", params={"state": state, "error": "access_denied"}, follow_redirects=False
        )
        self.assertEqual(res.headers["location"], "https://automation.example.com/login?google_error=cancelled")

    def test_signup_requires_a_business_name(self):
        res = self.client.get("/api/auth/google/signup/start?business_name=", follow_redirects=False)
        self.assertEqual(res.status_code, 422)
        res = self.client.get("/api/auth/google/signup/start?business_name=%20%20", follow_redirects=False)
        self.assertEqual(res.status_code, 422)

    def test_exchange_rejects_unknown_and_expired_codes(self):
        self.assertEqual(self.client.post("/api/auth/google/exchange", json={"code": "x" * 40}).status_code, 401)
        email = self._email()
        code = self._code_from(self._signup(email, "sub-expire"))
        db = SessionLocal()
        try:
            for row in db.scalars(select(OAuthLoginCode)).all():
                row.expires_at = row.expires_at.replace(year=2000)
            db.commit()
        finally:
            db.close()
        self.assertEqual(self.client.post("/api/auth/google/exchange", json={"code": code}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
