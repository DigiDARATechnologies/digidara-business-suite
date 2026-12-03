import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-login-otp-secret"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret"

from flask_jwt_extended import create_access_token, create_refresh_token, decode_token
from app import create_app
from extensions import db
from models import AuthSession, Integration, LoginOtpChallenge, Tenant, User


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

    def test_change_password_enforces_the_employee_password_minimum(self):
        staff = User.query.filter_by(login_id="staff").one()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(staff.id))}"}
        rejected = self.client.post("/api/auth/change-password", json={
            "current_password": "Staff@1234", "new_password": "a",
        }, headers=headers)
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("12-128 characters", rejected.get_json()["message"])
        self.assertTrue(staff.check_password("Staff@1234"))

    def test_staff_can_change_own_password_with_confirmation(self):
        staff = User.query.filter_by(login_id="staff").one()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(staff.id))}"}
        mismatch = self.client.post("/api/auth/change-password", json={
            "current_password": "Staff@1234",
            "new_password": "Updated!Orbit2026",
            "new_password_confirmation": "Different@1234",
        }, headers=headers)
        self.assertEqual(mismatch.status_code, 400)
        self.assertTrue(staff.check_password("Staff@1234"))

        changed = self.client.post("/api/auth/change-password", json={
            "current_password": "Staff@1234",
            "new_password": "Updated!Orbit2026",
            "new_password_confirmation": "Updated!Orbit2026",
        }, headers=headers)
        self.assertEqual(changed.status_code, 200)
        self.assertTrue(staff.check_password("Updated!Orbit2026"))
        self.assertFalse(staff.check_password("Staff@1234"))

    def test_login_uses_workspace_to_disambiguate_same_identifier_across_tenants(self):
        db.session.add(Tenant(id=2, name="Other Company", slug="other-company", status="active"))
        other_staff = User(
            name="Other Staff",
            login_id="staff",
            email="staff@other-company.example",
            phone="+919000000002",
            role="staff",
            is_active=1,
            otp_enabled=0,
            tenant_id=2,
        )
        other_staff.set_password("Other@1234")
        db.session.add(other_staff)
        db.session.commit()

        ambiguous = self.client.post("/api/auth/login", json={
            "email": "staff",
            "password": "Staff@1234",
            "login_type": "staff",
        })
        self.assertEqual(ambiguous.status_code, 400)
        self.assertIn("workspace", ambiguous.get_json()["message"].lower())

        selected = self.client.post("/api/auth/login", json={
            "email": "staff",
            "password": "Staff@1234",
            "login_type": "staff",
            "tenant_slug": "test-tenant",
        })
        self.assertEqual(selected.status_code, 200)
        self.assertEqual(selected.get_json()["user"]["tenant"]["slug"], "test-tenant")

        wrong_company = self.client.post("/api/auth/login", json={
            "email": "staff",
            "password": "Staff@1234",
            "login_type": "staff",
            "tenant_slug": "other-company",
        })
        self.assertEqual(wrong_company.status_code, 401)

    def test_missing_refresh_token_uses_the_standard_message_shape(self):
        response = self.client.post("/api/auth/refresh")
        self.assertEqual(response.status_code, 401)
        self.assertIn("message", response.get_json())
        self.assertNotIn("msg", response.get_json())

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
        response_data = response.get_json()
        challenge_id = response_data["challenge_id"]
        self.assertNotIn("access_token", response_data)
        self.assertEqual(response_data["delivery_channel"], "whatsapp")
        self.assertEqual(response_data["destination_hint"], "******9579")
        self.assertEqual(captured["to"], "916369979579")
        self.assertEqual(captured["template"], "staff_login_otp")
        self.assertEqual(len(captured["otp"]), 6)
        self.assertEqual(captured["url_button_otp"], captured["otp"])
        challenge = db.session.get(LoginOtpChallenge, challenge_id)
        self.assertEqual(challenge.delivery_status, "sent")
        self.assertEqual(challenge.delivery_channel, "whatsapp")
        self.assertEqual(challenge.recipient_hint, "******9579")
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

    @patch("routes.auth.send_email")
    @patch("routes.auth.send_whatsapp_template")
    def test_unconfigured_whatsapp_sends_login_otp_to_employee_email(self, send_template, send_email):
        send_template.return_value = {
            "ok": False,
            "skipped": True,
            "error": "WhatsApp credentials are not configured.",
        }
        send_email.return_value = {"ok": True}

        with patch("routes.auth.new_otp", return_value="123456"):
            response = self.client.post("/api/auth/login", json={
                "email": "admin",
                "password": "Admin@1234",
                "login_type": "admin",
            })

        self.assertEqual(response.status_code, 202)
        data = response.get_json()
        self.assertEqual(data["delivery_channel"], "email")
        self.assertEqual(data["destination_hint"], "a****@digidaratechnologies.com")
        send_email.assert_called_once()
        args, kwargs = send_email.call_args
        self.assertEqual(args[0], "admin@digidaratechnologies.com")
        self.assertIn("login code", args[1].lower())
        self.assertIn("123456", args[2])
        self.assertEqual(kwargs["tenant_id"], 1)

        challenge = db.session.get(LoginOtpChallenge, data["challenge_id"])
        self.assertEqual(challenge.delivery_status, "sent")
        self.assertEqual(challenge.delivery_channel, "email")
        self.assertEqual(challenge.recipient_hint, "a****@digidaratechnologies.com")

        verified = self.client.post("/api/auth/verify-otp", json={
            "challenge_id": data["challenge_id"],
            "otp": "123456",
        })
        self.assertEqual(verified.status_code, 200)
        self.assertTrue(verified.get_json()["authenticated"])

    @patch("routes.auth.send_email", return_value={"ok": True})
    @patch("routes.auth.send_whatsapp_template", return_value={"ok": True})
    def test_staff_login_prefers_email_even_when_whatsapp_is_available(self, send_template, send_email):
        staff = User.query.filter_by(login_id="staff").one()
        staff.otp_enabled = True
        db.session.commit()

        with patch("routes.auth.new_otp", return_value="123456"):
            response = self.client.post("/api/auth/login", json={
                "email": "staff",
                "password": "Staff@1234",
                "login_type": "staff",
            })

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.get_json()["delivery_channel"], "email")
        send_email.assert_called_once()
        send_template.assert_not_called()

    @patch("routes.auth.send_email", return_value={"ok": True})
    @patch("routes.auth.send_whatsapp_template", return_value={"ok": True})
    def test_staff_login_replaces_an_unexpired_whatsapp_challenge(self, send_template, send_email):
        staff = User.query.filter_by(login_id="staff").one()
        staff.otp_enabled = True
        previous = LoginOtpChallenge(
            id="previous-whatsapp-challenge",
            user_id=staff.id,
            otp_hash="previous",
            expires_at=datetime.utcnow() + timedelta(minutes=5),
            last_sent_at=datetime.utcnow(),
            delivery_status="sent",
            delivery_channel="whatsapp",
            tenant_id=staff.tenant_id,
        )
        db.session.add(previous)
        db.session.commit()

        response = self.client.post("/api/auth/login", json={
            "email": "staff",
            "password": "Staff@1234",
            "login_type": "staff",
        })

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.get_json()["delivery_channel"], "email")
        self.assertNotEqual(response.get_json()["challenge_id"], previous.id)
        self.assertIsNotNone(db.session.get(LoginOtpChallenge, previous.id).consumed_at)
        send_email.assert_called_once()
        send_template.assert_not_called()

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

    @patch("routes.auth.send_email", return_value={"ok": True})
    @patch("routes.auth.send_whatsapp_template")
    def test_missing_database_phone_falls_back_to_email(self, send_template, send_email):
        user = User.query.filter_by(login_id="admin").one()
        user.phone = None
        db.session.commit()
        with patch("routes.auth.new_otp", return_value="123456"):
            response = self.client.post("/api/auth/login", json={
                "email": "admin",
                "password": "Admin@1234",
                "login_type": "admin",
            })

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.get_json()["delivery_channel"], "email")
        send_template.assert_not_called()
        send_email.assert_called_once()
        self.assertEqual(LoginOtpChallenge.query.count(), 1)

    @patch("routes.auth.send_email", return_value={"ok": True})
    @patch("routes.auth.send_whatsapp_template", return_value={
        "ok": False, "skipped": True, "error": "WhatsApp credentials are not configured."
    })
    def test_unconfigured_whatsapp_uses_tenant_settings_email(
        self, _send_template, send_email
    ):
        with patch("routes.auth.new_otp", return_value="123456"):
            response = self.client.post("/api/auth/login", json={
                "email": "admin",
                "password": "Admin@1234",
                "login_type": "admin",
            })

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.get_json()["delivery_channel"], "email")
        args, kwargs = send_email.call_args
        self.assertEqual(args[0], "admin@digidaratechnologies.com")
        self.assertIn("123456", args[2])
        self.assertEqual(kwargs["tenant_id"], 1)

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

    @patch("services.tenant_welcome_service.configured", return_value=True)
    @patch("services.tenant_welcome_service.send_account_email")
    def test_tenant_owner_receives_branded_welcome_email_only_once(self, send_account_email, _configured):
        user = User.query.filter_by(login_id="admin").one()
        user.otp_enabled = 0
        user.email_verified_at = datetime.utcnow()
        db.session.commit()
        credentials = {
            "email": "admin",
            "password": "Admin@1234",
            "login_type": "admin",
        }

        first = self.client.post("/api/auth/login", json=credentials)
        second = self.client.post("/api/auth/login", json=credentials)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        send_account_email.assert_called_once()
        args, kwargs = send_account_email.call_args
        self.assertEqual(args[0], user.email)
        self.assertIn("Welcome to DigiDARA AI Powered CRM", args[1])
        self.assertIn("warm welcome", args[2])
        self.assertIn("Open your CRM workspace", kwargs["html"])
        self.assertIsNotNone(db.session.get(User, user.id).welcome_email_sent_at)

    @patch("services.tenant_welcome_service.configured", return_value=True)
    @patch("services.tenant_welcome_service.send_account_email", side_effect=OSError("SMTP unavailable"))
    def test_welcome_email_failure_does_not_block_first_login(self, _send_account_email, _configured):
        user = User.query.filter_by(login_id="admin").one()
        user.otp_enabled = 0
        user.email_verified_at = datetime.utcnow()
        db.session.commit()

        response = self.client.post("/api/auth/login", json={
            "email": "admin",
            "password": "Admin@1234",
            "login_type": "admin",
        })

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["authenticated"])
        self.assertIsNone(db.session.get(User, user.id).welcome_email_sent_at)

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

    def test_tely_product_visibility_is_shared_by_the_whole_workspace(self):
        staff = User.query.filter_by(login_id="staff").one()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(staff.id))}"}

        unavailable = self.client.get("/api/auth/me", headers=headers)
        self.assertFalse(unavailable.get_json()["tenant"]["products"]["tely"])

        db.session.add(Integration(
            tenant_id=staff.tenant_id,
            name="Tely Calling",
            type="tely",
            is_active=True,
            config={},
        ))
        db.session.commit()

        available = self.client.get("/api/auth/me", headers=headers)
        self.assertTrue(available.get_json()["tenant"]["products"]["tely"])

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
