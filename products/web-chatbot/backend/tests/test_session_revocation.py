import os
import sys
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

from database import SessionLocal
from main import app
from models import PasswordResetToken, Tenant, User
from rate_limit import auth_limiter
from security import hash_reset_token


class SessionRevocationTests(unittest.TestCase):
    """Password reset must revoke every session token issued before it --
    see the '[Security] Password reset does not revoke existing
    script-readable 7-day JWT sessions' bug board entry.

    These tests hit the real configured database (DATABASE_URL is already
    set for the whole process via the container's env_file by the time this
    module's os.environ.setdefault runs, so it's not actually sqlite here --
    same as every other test file), so the email is randomized per run and
    every created row is cleaned up in tearDown rather than relying on an
    ephemeral throwaway database.
    """

    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        self.email = f"revoke-test-{uuid.uuid4().hex}@example.com"

    def tearDown(self):
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            if user is not None:
                db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id).delete()
                tenant_id = user.tenant_id
                db.delete(user)
                db.flush()  # bulk delete below runs immediately, so the user delete must be flushed first
                db.query(Tenant).filter(Tenant.id == tenant_id).delete()
                db.commit()
        finally:
            db.close()

    def test_reset_password_revokes_prior_tokens_but_not_a_fresh_login(self):
        signup = self.client.post(
            "/api/auth/signup",
            json={"business_name": "Revocation Co", "email": self.email, "password": "OldPassw0rd!"},
        )
        self.assertEqual(signup.status_code, 201)
        old_token = signup.json()["access_token"]

        # The pre-reset token works.
        me_before = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_token}"})
        self.assertEqual(me_before.status_code, 200)

        # Issue a reset token directly -- forgot-password no longer returns
        # the raw token via the API by design (see the raw-token-in-logs fix).
        raw_reset_token = uuid.uuid4().hex
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            db.add(PasswordResetToken(
                user_id=user.id,
                token_hash=hash_reset_token(raw_reset_token),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            ))
            db.commit()
        finally:
            db.close()

        reset = self.client.post(
            "/api/auth/reset-password", json={"token": raw_reset_token, "new_password": "NewPassw0rd!"}
        )
        self.assertEqual(reset.status_code, 200)

        # The token issued before the reset must now be rejected.
        me_after = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_token}"})
        self.assertEqual(me_after.status_code, 401)

        # A fresh login with the new password still works. Sleep well past
        # the 1-second boundary JWT iat/password_changed_at are truncated to
        # (a tight margin here is flaky -- real HTTP/DB round-trips before
        # this point already eat into whatever's left of the current second),
        # so this new token's iat can't land in the same integer second as
        # password_changed_at (that exact-same-second case is deliberately
        # treated as "before" -- see the <=, not <, comment in auth.current_user).
        time.sleep(2.0)
        login = self.client.post(
            "/api/auth/login", json={"email": self.email, "password": "NewPassw0rd!"}
        )
        self.assertEqual(login.status_code, 200)
        new_token = login.json()["access_token"]
        me_new = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"})
        self.assertEqual(me_new.status_code, 200)

        # The old password no longer works either.
        old_login = self.client.post(
            "/api/auth/login", json={"email": self.email, "password": "OldPassw0rd!"}
        )
        self.assertEqual(old_login.status_code, 401)


if __name__ == "__main__":
    unittest.main()
