"""Login must resolve the right workspace when an email exists in several.

Regression for a QA finding (2026-09-24): emails are unique per tenant, but
login looked up by email alone with .first(), so a user whose email also
existed in an older tenant could never sign in (always 401).
"""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-tenant-login-secret"
os.environ["JWT_SECRET_KEY"] = "test-tenant-login-jwt-secret-0123456789"

from app import create_app
from extensions import db
from models import Tenant, User


class TenantLoginTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, AUTH_LOGIN_RATE_LIMIT="1000 per minute")
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=1, name="Tenant A", slug="tenant-a", status="active"),
            Tenant(id=2, name="Tenant B", slug="tenant-b", status="active"),
            Tenant(id=3, name="Tenant C", slug="tenant-c", status="suspended"),
        ])
        db.session.flush()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def add_user(self, tenant_id, email, password, role="staff", active=1):
        user = User(name=f"{email}-{tenant_id}", email=email, login_id=email, role=role, is_active=active, tenant_id=tenant_id, otp_enabled=0)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    def login(self, email, password, login_type="staff", **extra):
        return self.client.post("/api/auth/login", json={"email": email, "password": password, "login_type": login_type, **extra})

    def test_same_email_in_two_workspaces_each_signs_in_with_their_own_password(self):
        a = self.add_user(1, "shared@example.com", "Alpha@12345")
        b = self.add_user(2, "shared@example.com", "Bravo@12345")

        first = self.login("shared@example.com", "Alpha@12345")
        second = self.login("shared@example.com", "Bravo@12345")

        self.assertEqual(200, first.status_code)
        self.assertEqual(a.id, first.get_json()["user"]["id"])
        # Before the fix this was always 401: login resolved to tenant A's row.
        self.assertEqual(200, second.status_code)
        self.assertEqual(b.id, second.get_json()["user"]["id"])
        self.assertEqual(2, second.get_json()["user"]["tenant_id"])

    def test_wrong_password_is_still_rejected_and_reveals_no_workspaces(self):
        self.add_user(1, "shared@example.com", "Alpha@12345")
        self.add_user(2, "shared@example.com", "Bravo@12345")
        response = self.login("shared@example.com", "nope")
        self.assertEqual(401, response.status_code)
        self.assertNotIn("workspaces", response.get_json())

    def test_same_password_in_two_workspaces_asks_which_one(self):
        self.add_user(1, "shared@example.com", "Same@12345")
        b = self.add_user(2, "shared@example.com", "Same@12345")

        response = self.login("shared@example.com", "Same@12345")
        self.assertEqual(409, response.status_code)
        body = response.get_json()
        self.assertEqual("workspace_required", body["code"])
        self.assertEqual({"tenant-a", "tenant-b"}, {item["slug"] for item in body["workspaces"]})

        chosen = self.login("shared@example.com", "Same@12345", tenant="tenant-b")
        self.assertEqual(200, chosen.status_code)
        self.assertEqual(b.id, chosen.get_json()["user"]["id"])

    def test_workspace_choice_cannot_reach_a_workspace_where_the_password_is_wrong(self):
        self.add_user(1, "shared@example.com", "Alpha@12345")
        self.add_user(2, "shared@example.com", "Bravo@12345")
        response = self.login("shared@example.com", "Alpha@12345", tenant="tenant-b")
        self.assertEqual(401, response.status_code)

    def test_admin_and_staff_login_pick_the_matching_role_across_workspaces(self):
        admin = self.add_user(1, "boss@example.com", "Same@12345", role="admin")
        staff = self.add_user(2, "boss@example.com", "Same@12345", role="staff")
        as_admin = self.login("boss@example.com", "Same@12345", login_type="admin")
        as_staff = self.login("boss@example.com", "Same@12345", login_type="staff")
        self.assertEqual(admin.id, as_admin.get_json()["user"]["id"])
        self.assertEqual(staff.id, as_staff.get_json()["user"]["id"])

    def test_wrong_portal_still_gets_the_use_the_other_login_message(self):
        self.add_user(1, "boss@example.com", "Same@12345", role="admin")
        response = self.login("boss@example.com", "Same@12345", login_type="staff")
        self.assertEqual(403, response.status_code)

    def test_inactive_user_and_suspended_workspace_cannot_sign_in(self):
        self.add_user(1, "off@example.com", "Same@12345", active=0)
        self.add_user(3, "susp@example.com", "Same@12345")
        self.assertEqual(401, self.login("off@example.com", "Same@12345").status_code)
        self.assertEqual(401, self.login("susp@example.com", "Same@12345").status_code)

    def test_single_workspace_login_is_unchanged(self):
        user = self.add_user(1, "solo@example.com", "Solo@12345")
        response = self.login("solo@example.com", "Solo@12345")
        self.assertEqual(200, response.status_code)
        self.assertEqual(user.id, response.get_json()["user"]["id"])


if __name__ == "__main__":
    unittest.main()
