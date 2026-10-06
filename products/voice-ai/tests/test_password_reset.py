"""Forgot password: one-time, expiring, hashed reset links; no account
enumeration; a reset clears lockout and signs the user out everywhere."""

import datetime
import os
import time
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import auth as auth_api
from app.services import password_reset_service as svc


def _request():
    req = MagicMock()
    req.client.host = "127.0.0.1"
    return req


class RequestResetTests(unittest.TestCase):
    def test_unknown_email_sends_nothing(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = []
        with patch.object(svc, "send_email") as send:
            self.assertEqual(svc.request_reset(db, "nobody@example.com"), 0)
        send.assert_not_called()

    def test_one_email_lists_a_link_per_workspace_and_stores_only_hashes(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = [
            {"id": 1, "full_name": "Ranj", "tenant_name": "DigiDara", "workspace_slug": "digidara"},
            {"id": 9, "full_name": "Ranj", "tenant_name": "Acme", "workspace_slug": "acme"},
        ]
        with patch.object(svc, "send_email") as send:
            self.assertEqual(svc.request_reset(db, "Ranj@Example.com "), 2)
        to, subject, text = send.call_args.args[:3]
        self.assertEqual(to, "ranj@example.com")
        self.assertEqual(text.count("/reset-password?token="), 2)
        self.assertIn("workspace: digidara", text)
        inserts = [c.args for c in db.cursor.return_value.execute.call_args_list if "INSERT INTO password_reset_tokens" in c.args[0]]
        self.assertEqual(len(inserts), 2)
        for _sql, params in inserts:
            stored_hash = params[1]
            self.assertEqual(len(stored_hash), 64)          # SHA-256 hex, not the token
            self.assertNotIn(stored_hash, text)


class ResetPasswordTests(unittest.TestCase):
    def test_short_password_is_refused(self):
        with self.assertRaises(ValueError):
            svc.reset_password(MagicMock(), "t" * 40, "short")

    def test_unknown_used_or_expired_link_is_refused(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        with self.assertRaises(svc.ResetTokenInvalid):
            svc.reset_password(db, "t" * 40, "a-good-new-password")

    def test_valid_link_sets_password_clears_lockout_and_closes_all_links(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {
            "id": 5, "user_id": 1, "email": "ranj@example.com", "workspace_slug": "digidara",
        }
        result = svc.reset_password(db, "t" * 40, "a-good-new-password")
        self.assertEqual(result["workspace_slug"], "digidara")
        sqls = [c.args[0] for c in db.cursor.return_value.execute.call_args_list]
        update_user = next(s for s in sqls if s.strip().startswith("UPDATE app_users"))
        self.assertIn("password_changed_at=UTC_TIMESTAMP()", update_user)
        self.assertIn("locked_until=NULL", update_user)
        self.assertTrue(any("UPDATE password_reset_tokens SET used_at" in s for s in sqls))


class ForgotEndpointTests(unittest.TestCase):
    def test_same_reply_whether_or_not_the_account_exists(self):
        with patch.object(auth_api, "email_configured", return_value=True), \
             patch.object(auth_api.password_reset_service, "request_reset", side_effect=[0, 1]):
            a = auth_api.forgot_password.__wrapped__(_request(), auth_api.ForgotPasswordInput(email="x@example.com"), MagicMock())
            b = auth_api.forgot_password.__wrapped__(_request(), auth_api.ForgotPasswordInput(email="y@example.com"), MagicMock())
        self.assertEqual(a, b)

    def test_missing_smtp_is_reported_before_any_lookup(self):
        with patch.object(auth_api, "email_configured", return_value=False), \
             patch.object(auth_api.password_reset_service, "request_reset") as lookup:
            with self.assertRaises(HTTPException) as raised:
                auth_api.forgot_password.__wrapped__(_request(), auth_api.ForgotPasswordInput(email="x@example.com"), MagicMock())
        self.assertEqual(raised.exception.status_code, 503)
        lookup.assert_not_called()


class SignOutEverywhereTests(unittest.TestCase):
    def setUp(self):
        self._env = patch.dict(os.environ, {"JWT_SECRET": "x" * 40})
        self._env.start()

    def tearDown(self):
        self._env.stop()

    def _user(self, changed_at):
        return {"id": 1, "tenant_id": 1, "email": "a@b.co", "full_name": "A", "role_code": "admin",
                "is_active": True, "password_changed_at": changed_at,
                "tenant_name": "T", "workspace_slug": "t"}

    def _check(self, token, changed_at):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = self._user(changed_at)
        return auth_api._authenticated_user(f"Bearer {token}", db)

    def test_token_issued_before_a_reset_is_rejected(self):
        token = auth_api.issue_token(self._user(None))
        later = datetime.datetime.utcfromtimestamp(time.time() + 120)
        with self.assertRaises(HTTPException) as raised:
            self._check(token, later)
        self.assertEqual(raised.exception.status_code, 401)

    def test_token_issued_after_the_reset_works(self):
        earlier = datetime.datetime.utcfromtimestamp(time.time() - 120)
        token = auth_api.issue_token(self._user(None))
        self.assertEqual(self._check(token, earlier)["id"], 1)

    def test_users_who_never_reset_are_unaffected(self):
        token = auth_api.issue_token(self._user(None))
        self.assertEqual(self._check(token, None)["id"], 1)


if __name__ == "__main__":
    unittest.main()
