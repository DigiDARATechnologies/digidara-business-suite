import datetime
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-sso-secret"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret"

import jwt
from app import create_app
from extensions import db
from models import Tenant, TenantSyncSource, User

SSO_SECRET = "test-only-people-crm-sso-secret-00000000000"


def people_token(email="ada@example.com", name="Ada Lovelace", role="EMPLOYEE", **overrides):
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "iss": "people",
        "aud": "crm",
        "email": email,
        "name": name,
        "role": role,
        "people_tenant_id": 17,
        "iat": now,
        "exp": now + datetime.timedelta(seconds=120),
    }
    payload.update(overrides)
    return jwt.encode(payload, SSO_SECRET, algorithm="HS256")


class SsoLoginTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            PEOPLE_CRM_SSO_SECRET=SSO_SECRET,
            JWT_COOKIE_SECURE=False,
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.add(Tenant(id=2, name="Other Tenant", slug="other-tenant", status="active"))
        db.session.add(TenantSyncSource(crm_tenant_id=1, source_system="people", source_tenant_id="17"))
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_first_time_login_provisions_a_new_crm_user(self):
        response = self.client.post("/api/auth/sso", json={"token": people_token()})
        self.assertEqual(200, response.status_code)
        body = response.get_json()
        self.assertTrue(body["authenticated"])
        self.assertNotIn("access_token", body)
        self.assertNotIn("refresh_token", body)
        self.assertEqual("ada@example.com", body["user"]["email"])
        self.assertIsNotNone(self.client.get_cookie("access_token_cookie", path="/api"))
        self.assertIsNotNone(self.client.get_cookie("refresh_token_cookie", path="/api/auth"))

        user = User.query.filter_by(email="ada@example.com").one()
        self.assertEqual("Ada Lovelace", user.name)
        self.assertEqual("employee", user.role)  # EMPLOYEE is not an admin-shaped People role
        self.assertEqual(0, user.otp_enabled)
        self.assertTrue(user.is_active)

    def test_people_admin_roles_do_not_create_crm_admins(self):
        for role in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "HR_ADMIN"):
            with self.subTest(role=role):
                email = f"{role.lower()}@example.com"
                response = self.client.post(
                    "/api/auth/sso", json={"token": people_token(email=email, role=role)}
                )
                self.assertEqual(200, response.status_code)
                self.assertEqual("employee", User.query.filter_by(email=email).one().role)

    def test_unmapped_company_admin_cannot_enter_or_create_crm_admin(self):
        response = self.client.post(
            "/api/auth/sso", json={"token": people_token(email="outside@example.com", role="COMPANY_ADMIN", people_tenant_id=99)}
        )
        self.assertEqual(403, response.status_code)
        self.assertEqual(0, User.query.count())

    def test_mapped_other_tenant_is_isolated(self):
        db.session.add(TenantSyncSource(crm_tenant_id=2, source_system="people", source_tenant_id="18"))
        db.session.commit()
        response = self.client.post(
            "/api/auth/sso", json={"token": people_token(role="COMPANY_ADMIN", people_tenant_id=18)}
        )
        self.assertEqual(200, response.status_code)
        self.assertEqual(2, User.query.filter_by(email="ada@example.com").one().tenant_id)
        self.assertEqual("employee", User.query.filter_by(email="ada@example.com").one().role)

    def test_existing_crm_role_is_not_overwritten_by_people_role(self):
        user = User(tenant_id=1, name="CRM Admin", email="ada@example.com", role="admin", is_active=1)
        user.set_password("Password@123")
        db.session.add(user)
        db.session.commit()
        response = self.client.post("/api/auth/sso", json={"token": people_token(role="EMPLOYEE")})
        self.assertEqual(200, response.status_code)
        self.assertEqual("admin", User.query.filter_by(tenant_id=1, email="ada@example.com").one().role)

    def test_inactive_mapped_crm_tenant_is_rejected(self):
        db.session.get(Tenant, 1).status = "suspended"
        db.session.commit()
        response = self.client.post("/api/auth/sso", json={"token": people_token(role="COMPANY_ADMIN")})
        self.assertEqual(403, response.status_code)
        self.assertEqual(0, User.query.count())

    def test_missing_or_invalid_people_tenant_is_rejected(self):
        for value in (None, "17", True, 0):
            with self.subTest(value=value):
                token = people_token(people_tenant_id=value)
                response = self.client.post("/api/auth/sso", json={"token": token})
                self.assertEqual(401, response.status_code)
        self.assertEqual(0, User.query.count())

    def test_legacy_token_without_tenant_claim_is_rejected(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        token = jwt.encode({
            "iss": "people", "aud": "crm", "email": "ada@example.com",
            "iat": now, "exp": now + datetime.timedelta(seconds=120),
        }, SSO_SECRET, algorithm="HS256")
        response = self.client.post("/api/auth/sso", json={"token": token})
        self.assertEqual(401, response.status_code)
        self.assertEqual(0, User.query.count())

    def test_returning_person_reuses_the_same_crm_account_not_a_second_one(self):
        first = self.client.post("/api/auth/sso", json={"token": people_token()})
        second = self.client.post("/api/auth/sso", json={"token": people_token(name="Ada L.")})
        self.assertEqual(200, first.status_code)
        self.assertEqual(200, second.status_code)
        self.assertEqual(1, User.query.filter_by(email="ada@example.com").count())

    def test_a_suspended_crm_account_is_rejected_even_with_a_valid_people_token(self):
        self.client.post("/api/auth/sso", json={"token": people_token()})
        user = User.query.filter_by(email="ada@example.com").one()
        user.is_active = 0
        db.session.commit()

        response = self.client.post("/api/auth/sso", json={"token": people_token()})
        self.assertEqual(403, response.status_code)

    def test_wrong_signing_secret_is_rejected(self):
        bad_token = jwt.encode(
            {
                "iss": "people", "aud": "crm", "email": "ada@example.com", "name": "Ada", "role": "EMPLOYEE",
                "iat": datetime.datetime.now(datetime.timezone.utc),
                "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=120),
            },
            "a-completely-different-secret",
            algorithm="HS256",
        )
        response = self.client.post("/api/auth/sso", json={"token": bad_token})
        self.assertEqual(401, response.status_code)
        self.assertEqual(0, User.query.count())

    def test_expired_token_is_rejected(self):
        past = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=200)
        expired = people_token(iat=past, exp=past + datetime.timedelta(seconds=120))
        response = self.client.post("/api/auth/sso", json={"token": expired})
        self.assertEqual(401, response.status_code)

    def test_token_issued_for_a_different_audience_is_rejected(self):
        wrong_audience = people_token(aud="some-other-product")
        response = self.client.post("/api/auth/sso", json={"token": wrong_audience})
        self.assertEqual(401, response.status_code)

    def test_token_not_issued_by_people_is_rejected(self):
        impersonated = people_token(iss="not-people")
        response = self.client.post("/api/auth/sso", json={"token": impersonated})
        self.assertEqual(401, response.status_code)

    def test_endpoint_is_disabled_when_shared_login_is_not_configured(self):
        self.app.config["PEOPLE_CRM_SSO_SECRET"] = ""
        response = self.client.post("/api/auth/sso", json={"token": people_token()})
        self.assertEqual(503, response.status_code)


if __name__ == "__main__":
    unittest.main()
