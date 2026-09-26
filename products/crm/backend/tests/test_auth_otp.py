import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-login-otp-secret"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret"

from flask_jwt_extended import create_refresh_token, decode_token
from app import create_app
from extensions import db
from models import AuthSession, LoginOtpChallenge, Tenant, User


class LoginOtpTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            LOGIN_OTP_RESEND_SECONDS=60,
            LOGIN_OTP_MAX_SENDS=3,
            JWT_COOKIE_SECURE=False,
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()
        user = User(
            name="Digidara Admin",
            login_id="admin",
            email="admin@digidaratechnologies.com",
            phone="+916369979579",
            role="admin",
            is_active=1,
            otp_enabled=1, tenant_id=1,
        )
        user.set_password("Admin@1234")
        db.session.add(user)
        staff = User(
            name="Digidara Staff",
            login_id="staff",
            email="staff@digidaratechnologies.com",
            phone="+919000000001",
            role="staff",
            is_active=1,
            otp_enabled=0, tenant_id=1,
        )
        staff.set_password("Staff@1234")
        db.session.add(staff)
        db.session.commit()
        self.client = self.app.test_client()

    def login_staff(self):
        return self.client.post("/api/auth/login", json={
            "email": "staff",
            "password": "Staff@1234",
            "login_type": "staff",
        })

    def refresh_csrf(self):
        cookie = self.client.get_cookie("csrf_refresh_token")
        self.assertIsNotNone(cookie)
        return cookie.value

    def access_cookie(self):
        return self.client.get_cookie("access_token_cookie", path="/api")

    def refresh_cookie(self):
        return self.client.get_cookie("refresh_token_cookie", path="/api/auth")

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    @patch("routes.auth.send_whatsapp_template")
    def test_login_uses_database_phone_and_requires_valid_otp_before_issuing_jwt(self, send_template):
        captured = {}

        def sent(to, template, language, params, url_button_params):
            captured.update(
                to=to,
                template=template,
                language=language,
                otp=params[0],
                url_button_otp=url_button_params[0],
            )
            return {"ok": True, "data": {"messages": [{"id": "wamid.test-login"}]}}

        send_template.side_effect = sent
        response = self.client.post("/api/auth/login", json={
            "email": "admin",
            "password": "Admin@1234",
            "login_type": "admin",
        })

        self.assertEqual(response.status_code, 202)
        challenge_id = response.get_json()["challenge_id"]
        self.assertNotIn("access_token", response.get_json())
        self.assertEqual(captured["to"], "916369979579")
        self.assertEqual(captured["template"], "staff_login_otp")
        self.assertEqual(len(captured["otp"]), 6)
        self.assertEqual(captured["url_button_otp"], captured["otp"])
        challenge = db.session.get(LoginOtpChallenge, challenge_id)
        self.assertEqual(challenge.delivery_status, "sent")
        self.assertEqual(challenge.send_attempts, 1)
        self.assertEqual(challenge.meta_message_id, "wamid.test-login")

        incorrect = self.client.post("/api/auth/verify-otp", json={
            "challenge_id": challenge_id,
            "otp": "000000" if captured["otp"] != "000000" else "111111",
        })
        self.assertEqual(incorrect.status_code, 401)

        verified = self.client.post("/api/auth/verify-otp", json={
            "challenge_id": challenge_id,
            "otp": captured["otp"],
        })
        self.assertEqual(verified.status_code, 200)
        self.assertTrue(verified.get_json()["authenticated"])
        self.assertNotIn("access_token", verified.get_json())
        self.assertNotIn("refresh_token", verified.get_json())
        self.assertEqual(verified.get_json()["user"]["login_id"], "admin")

        reused = self.client.post("/api/auth/verify-otp", json={
            "challenge_id": challenge_id,
            "otp": captured["otp"],
        })
        self.assertEqual(reused.status_code, 401)

    @patch("routes.auth.send_whatsapp_template")
    def test_repeated_login_reuses_challenge_and_sends_only_once(self, send_template):
        send_template.return_value = {"ok": True, "data": {"messages": [{"id": "wamid.single"}]}}
        credentials = {"email": "admin", "password": "Admin@1234", "login_type": "admin"}

        first = self.client.post("/api/auth/login", json=credentials)
        second = self.client.post("/api/auth/login", json=credentials)

        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(first.get_json()["challenge_id"], second.get_json()["challenge_id"])
        self.assertEqual(send_template.call_count, 1)
        self.assertEqual(LoginOtpChallenge.query.count(), 1)

    @patch("routes.auth.send_whatsapp_template")
    def test_missing_database_phone_does_not_send_otp(self, send_template):
        user = User.query.filter_by(login_id="admin").one()
        user.phone = None
        db.session.commit()
        response = self.client.post("/api/auth/login", json={
            "email": "admin",
            "password": "Admin@1234",
            "login_type": "admin",
        })

        self.assertEqual(response.status_code, 409)
        send_template.assert_not_called()
        self.assertEqual(LoginOtpChallenge.query.count(), 0)

    @patch("routes.auth.send_whatsapp_template", return_value={"ok": False, "error": "not configured"})
    def test_delivery_failure_never_issues_tokens(self, _send_template):
        response = self.client.post("/api/auth/login", json={
            "email": "admin",
            "password": "Admin@1234",
            "login_type": "admin",
        })

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("access_token", response.get_json())
        challenge = LoginOtpChallenge.query.one()
        self.assertIsNotNone(challenge.consumed_at)

    @patch("routes.auth.send_whatsapp_template")
    def test_resend_invalidates_the_previous_otp(self, send_template):
        sent_otps = []
        self.app.config["LOGIN_OTP_RESEND_SECONDS"] = 0

        def sent(_to, _template, _language, params, url_button_params):
            self.assertEqual(url_button_params, params)
            sent_otps.append(params[0])
            return {"ok": True}

        send_template.side_effect = sent
        with patch("routes.auth.new_otp", side_effect=["123456", "654321"]):
            started = self.client.post("/api/auth/login", json={
                "email": "admin",
                "password": "Admin@1234",
                "login_type": "admin",
            }).get_json()
            resent = self.client.post("/api/auth/resend-otp", json={
                "challenge_id": started["challenge_id"],
            })

        self.assertEqual(resent.status_code, 200)
        challenge = db.session.get(LoginOtpChallenge, started["challenge_id"])
        self.assertEqual(challenge.send_attempts, 2)
        old_otp = self.client.post("/api/auth/verify-otp", json={
            "challenge_id": started["challenge_id"],
            "otp": sent_otps[0],
        })
        self.assertEqual(old_otp.status_code, 401)
        new_otp = self.client.post("/api/auth/verify-otp", json={
            "challenge_id": started["challenge_id"],
            "otp": sent_otps[1],
        })
        self.assertEqual(new_otp.status_code, 200)

    @patch("routes.auth.send_whatsapp_template")
    def test_otp_must_be_exactly_six_ascii_digits(self, send_template):
        send_template.return_value = {"ok": True}
        with patch("routes.auth.new_otp", return_value="123456"):
            started = self.client.post("/api/auth/login", json={
                "email": "admin", "password": "Admin@1234", "login_type": "admin",
            }).get_json()

        malformed = self.client.post("/api/auth/verify-otp", json={
            "challenge_id": started["challenge_id"], "otp": "1a2b3c4d5e6",
        })
        self.assertEqual(malformed.status_code, 401)
        self.assertEqual(db.session.get(LoginOtpChallenge, started["challenge_id"]).attempts, 1)

    @patch("routes.auth.send_whatsapp_template")
    def test_resend_preserves_the_incorrect_attempt_budget(self, send_template):
        send_template.return_value = {"ok": True}
        self.app.config["LOGIN_OTP_RESEND_SECONDS"] = 0
        with patch("routes.auth.new_otp", side_effect=["123456", "654321"]):
            started = self.client.post("/api/auth/login", json={
                "email": "admin", "password": "Admin@1234", "login_type": "admin",
            }).get_json()
            self.client.post("/api/auth/verify-otp", json={
                "challenge_id": started["challenge_id"], "otp": "000000",
            })
            resent = self.client.post("/api/auth/resend-otp", json={
                "challenge_id": started["challenge_id"],
            })

        self.assertEqual(resent.status_code, 200)
        challenge = db.session.get(LoginOtpChallenge, started["challenge_id"])
        self.assertEqual(challenge.attempts, 1)
        self.assertEqual(challenge.send_attempts, 2)

    @patch("routes.auth.send_whatsapp_template")
    def test_resend_limit_stops_unbounded_otp_delivery(self, send_template):
        send_template.return_value = {"ok": True}
        self.app.config.update(LOGIN_OTP_RESEND_SECONDS=0, LOGIN_OTP_MAX_SENDS=2)
        with patch("routes.auth.new_otp", side_effect=["123456", "654321"]):
            started = self.client.post("/api/auth/login", json={
                "email": "admin", "password": "Admin@1234", "login_type": "admin",
            }).get_json()
            first_resend = self.client.post("/api/auth/resend-otp", json={
                "challenge_id": started["challenge_id"],
            })
            blocked = self.client.post("/api/auth/resend-otp", json={
                "challenge_id": started["challenge_id"],
            })

        self.assertEqual(first_resend.status_code, 200)
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("resend limit", blocked.get_json()["message"])
        self.assertEqual(send_template.call_count, 2)

    @patch("routes.auth.send_whatsapp_template", return_value={"ok": True})
    def test_account_quota_blocks_new_challenge_after_resends(self, send_template):
        self.app.config.update(LOGIN_OTP_RESEND_SECONDS=0, LOGIN_OTP_MAX_SENDS_PER_HOUR=2)
        credentials = {"email": "admin", "password": "Admin@1234", "login_type": "admin"}

        started = self.client.post("/api/auth/login", json=credentials)
        self.assertEqual(started.status_code, 202)
        challenge_id = started.get_json()["challenge_id"]
        resent = self.client.post("/api/auth/resend-otp", json={"challenge_id": challenge_id})
        self.assertEqual(resent.status_code, 200)

        challenge = db.session.get(LoginOtpChallenge, challenge_id)
        challenge.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()
        blocked = self.client.post("/api/auth/login", json=credentials)

        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked.headers["Retry-After"]), 0)
        self.assertEqual(send_template.call_count, 2)
        self.assertEqual(LoginOtpChallenge.query.count(), 1)

    @patch("routes.auth.send_whatsapp_template", return_value={"ok": True})
    def test_account_quota_applies_to_resend_across_ip_addresses(self, send_template):
        self.app.config.update(LOGIN_OTP_RESEND_SECONDS=0, LOGIN_OTP_MAX_SENDS_PER_HOUR=1)
        started = self.client.post("/api/auth/login", json={
            "email": "admin", "password": "Admin@1234", "login_type": "admin",
        })
        blocked = self.client.post(
            "/api/auth/resend-otp",
            json={"challenge_id": started.get_json()["challenge_id"]},
            environ_base={"REMOTE_ADDR": "198.51.100.7"},
        )

        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked.headers["Retry-After"]), 0)
        self.assertEqual(send_template.call_count, 1)

    @patch("routes.auth.send_whatsapp_template")
    def test_repeated_password_login_reuses_the_active_otp_challenge(self, send_template):
        send_template.return_value = {"ok": True}
        self.app.config["LOGIN_OTP_RESEND_SECONDS"] = 0
        credentials = {"email": "admin", "password": "Admin@1234", "login_type": "admin"}

        first = self.client.post("/api/auth/login", json=credentials)
        second = self.client.post("/api/auth/login", json=credentials)

        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(first.get_json()["challenge_id"], second.get_json()["challenge_id"])
        self.assertEqual(send_template.call_count, 1)

    @patch("routes.auth.send_whatsapp_template")
    def test_explicitly_disabled_otp_keeps_legacy_login_compatible(self, send_template):
        user = User.query.filter_by(login_id="admin").one()
        user.otp_enabled = 0
        db.session.commit()

        response = self.client.post("/api/auth/login", json={
            "email": "admin",
            "password": "Admin@1234",
            "login_type": "admin",
        })

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["authenticated"])
        self.assertNotIn("access_token", response.get_json())
        self.assertIsNotNone(self.access_cookie())
        self.assertIsNotNone(self.refresh_cookie())
        send_template.assert_not_called()

    def test_admin_login_rejects_staff_accounts(self):
        response = self.client.post("/api/auth/login", json={
            "email": "staff",
            "password": "Staff@1234",
            "login_type": "admin",
        })

        self.assertEqual(response.status_code, 403)
        self.assertIn("Staff Login", response.get_json()["message"])
        self.assertNotIn("access_token", response.get_json())

    def test_staff_login_rejects_administrator_accounts(self):
        response = self.client.post("/api/auth/login", json={
            "email": "admin",
            "password": "Admin@1234",
            "login_type": "staff",
        })

        self.assertEqual(response.status_code, 403)
        self.assertIn("Admin Login", response.get_json()["message"])
        self.assertNotIn("access_token", response.get_json())

    def test_staff_login_accepts_non_admin_accounts(self):
        response = self.login_staff()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["user"]["role"], "staff")
        self.assertNotIn("access_token", response.get_json())
        self.assertNotIn("refresh_token", response.get_json())
        self.assertEqual(AuthSession.query.count(), 1)

    def test_password_login_uses_the_selected_workspace(self):
        second_tenant = Tenant(name="Second Tenant", slug="second-tenant", status="active")
        db.session.add(second_tenant)
        db.session.flush()
        second_staff = User(
            tenant_id=second_tenant.id,
            name="Second Staff",
            login_id="staff",
            email="second@example.com",
            role="staff",
            is_active=1,
            otp_enabled=0,
        )
        second_staff.set_password("Second@1234")
        db.session.add(second_staff)
        db.session.commit()

        ambiguous = self.client.post("/api/auth/login", json={
            "email": "staff", "password": "Staff@1234", "login_type": "staff",
        })
        self.assertEqual(ambiguous.status_code, 400)
        self.assertIn("workspace", ambiguous.get_json()["message"].lower())

        selected = self.client.post("/api/auth/login", json={
            "tenant_slug": "second-tenant",
            "email": "staff",
            "password": "Second@1234",
            "login_type": "staff",
        })
        self.assertEqual(selected.status_code, 200)
        self.assertEqual(selected.get_json()["user"]["tenant"]["slug"], "second-tenant")

    def test_refresh_rotates_tokens_and_keeps_an_active_user_signed_in(self):
        self.login_staff()
        old_refresh = self.refresh_cookie().value
        old_jti = AuthSession.query.one().refresh_jti

        renewed = self.client.post(
            "/api/auth/refresh",
            headers={"X-CSRF-TOKEN": self.refresh_csrf()},
        )

        self.assertEqual(renewed.status_code, 200)
        self.assertNotIn("access_token", renewed.get_json())
        self.assertNotIn("refresh_token", renewed.get_json())
        self.assertNotEqual(old_refresh, self.refresh_cookie().value)
        self.assertNotEqual(old_jti, AuthSession.query.one().refresh_jti)
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json()["login_id"], "staff")

        replay = self.app.test_client().post(
            "/api/auth/refresh",
            headers={"Authorization": f"Bearer {old_refresh}"},
        )
        self.assertEqual(replay.status_code, 401)

    def test_refresh_token_session_window_is_thirty_minutes(self):
        self.login_staff()

        claims = decode_token(self.refresh_cookie().value)
        self.assertGreaterEqual(claims["exp"] - claims["iat"], 29 * 60)
        self.assertLessEqual(claims["exp"] - claims["iat"], 30 * 60)
        self.assertEqual(claims["session_policy"], "idle-30-v1")
        self.assertEqual(claims["sid"], AuthSession.query.one().id)

    def test_logout_revokes_the_server_session_and_clears_auth_cookies(self):
        self.login_staff()
        refresh_token = self.refresh_cookie().value

        response = self.client.post(
            "/api/auth/logout",
            headers={"X-CSRF-TOKEN": self.refresh_csrf()},
        )

        self.assertEqual(response.status_code, 200)
        session = AuthSession.query.one()
        self.assertIsNotNone(session.revoked_at)
        self.assertEqual(session.revoke_reason, "logout")
        self.assertIsNone(self.access_cookie())
        self.assertIsNone(self.refresh_cookie())
        replay = self.app.test_client().post(
            "/api/auth/refresh",
            headers={"Authorization": f"Bearer {refresh_token}"},
        )
        self.assertEqual(replay.status_code, 401)

    def test_production_auth_cookies_are_secure_httponly_and_samesite_lax(self):
        self.app.config["JWT_COOKIE_SECURE"] = True
        response = self.login_staff()
        cookies = response.headers.getlist("Set-Cookie")
        access = next(value for value in cookies if value.startswith("access_token_cookie="))
        refresh = next(value for value in cookies if value.startswith("refresh_token_cookie="))
        for cookie in (access, refresh):
            self.assertIn("HttpOnly", cookie)
            self.assertIn("Secure", cookie)
            self.assertIn("SameSite=Lax", cookie)

    def test_refresh_rejects_tokens_from_the_old_long_lived_policy(self):
        staff = User.query.filter_by(login_id="staff").one()
        old_token = create_refresh_token(identity=str(staff.id))

        response = self.client.post(
            "/api/auth/refresh",
            headers={"Authorization": f"Bearer {old_token}"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn("updated security policy", response.get_json()["message"])

    def test_refresh_rejects_a_user_whose_access_was_deactivated(self):
        staff = User.query.filter_by(login_id="staff").one()
        token = create_refresh_token(identity=str(staff.id))
        staff.is_active = 0
        db.session.commit()

        response = self.client.post(
            "/api/auth/refresh",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn("no longer active", response.get_json()["message"])


if __name__ == "__main__":
    unittest.main()
