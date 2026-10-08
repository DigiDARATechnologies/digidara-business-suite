import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

from database import SessionLocal
from email_client import EmailNotConfigured
from main import app
from models import PasswordResetToken, Tenant, User
from rate_limit import auth_limiter
from security import hash_reset_token


class ForgotPasswordEmailTests(unittest.TestCase):
    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        self.email = f"forgot-test-{uuid.uuid4().hex}@example.com"
        signup = self.client.post(
            "/api/auth/signup",
            json={"business_name": "Forgot Co", "email": self.email, "password": "OldPassw0rd!"},
        )
        self.assertEqual(signup.status_code, 201)

    def tearDown(self):
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            if user is not None:
                db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id).delete()
                tenant_id = user.tenant_id
                db.delete(user)
                db.flush()
                db.query(Tenant).filter(Tenant.id == tenant_id).delete()
                db.commit()
        finally:
            db.close()

    def test_emails_a_working_reset_link_for_a_known_account(self):
        with mock.patch("routers.auth.send_email") as send, mock.patch.dict(
            os.environ, {"PUBLIC_APP_BASE_URL": "https://app.example.com/"}
        ):
            res = self.client.post("/api/auth/forgot-password", json={"email": self.email})
        self.assertEqual(res.status_code, 202)
        send.assert_called_once()
        kwargs = send.call_args.kwargs
        self.assertEqual(kwargs["to"], self.email)
        prefix = "https://app.example.com/reset-password?token="
        link_line = next(line for line in kwargs["body"].splitlines() if line.startswith(prefix))
        raw_token = link_line[len(prefix):]

        # The emailed token must actually work with /reset-password.
        reset = self.client.post("/api/auth/reset-password", json={"token": raw_token, "new_password": "NewPassw0rd!"})
        self.assertEqual(reset.status_code, 200)
        login = self.client.post("/api/auth/login", json={"email": self.email, "password": "NewPassw0rd!"})
        self.assertEqual(login.status_code, 200)

        # Single use.
        again = self.client.post("/api/auth/reset-password", json={"token": raw_token, "new_password": "Another1234"})
        self.assertEqual(again.status_code, 400)

    def test_unknown_account_gets_same_response_and_no_email(self):
        with mock.patch("routers.auth.send_email") as send:
            res = self.client.post("/api/auth/forgot-password", json={"email": f"nobody-{uuid.uuid4().hex}@example.com"})
        self.assertEqual(res.status_code, 202)
        self.assertEqual(res.json(), {"status": "if_account_exists_reset_instructions_were_sent"})
        send.assert_not_called()

    def test_email_failure_never_changes_the_response(self):
        for exc in (EmailNotConfigured("x"), RuntimeError("smtp down")):
            auth_limiter._buckets.clear()
            with mock.patch("routers.auth.send_email", side_effect=exc):
                res = self.client.post("/api/auth/forgot-password", json={"email": self.email})
            self.assertEqual(res.status_code, 202)

    def test_stored_token_is_hashed_not_raw(self):
        with mock.patch("routers.auth.send_email") as send:
            self.client.post("/api/auth/forgot-password", json={"email": self.email})
        body = send.call_args.kwargs["body"]
        raw = next(l for l in body.splitlines() if "token=" in l).split("token=")[1]
        db = SessionLocal()
        try:
            self.assertIsNotNone(db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(raw))))
            self.assertIsNone(db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == raw)))
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
