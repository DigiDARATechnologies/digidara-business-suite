import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-tenant-role-secret-key-at-least-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-tenant-role-jwt-secret-at-least-32-bytes"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Role, RolePermission, Tenant, User
from permissions import has_permission


class TenantRolePermissionsTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=1, name="One", slug="one", status="active", plan_code="premium", subscription_status="active", extra_user_count=5),
            Tenant(id=2, name="Two", slug="two", status="active", plan_code="premium", subscription_status="active", extra_user_count=5),
        ])
        db.session.flush()
        self.admins = []
        self.staff = []
        for tenant_id in (1, 2):
            db.session.add_all([
                Role(tenant_id=tenant_id, key="admin", label="Admin", is_system=1),
                Role(tenant_id=tenant_id, key="staff", label="Staff", is_system=1),
            ])
            admin = User(tenant_id=tenant_id, name="Admin", email=f"admin{tenant_id}@example.com", role="admin", is_active=1)
            staff = User(tenant_id=tenant_id, name="Staff", email=f"staff{tenant_id}@example.com", role="staff", is_active=1)
            for user in (admin, staff):
                user.set_password("Password@123")
                db.session.add(user)
            self.admins.append(admin)
            self.staff.append(staff)
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def headers(self, user):
        return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}

    def test_permission_update_stays_in_own_tenant(self):
        payload = {"permissions": {"reports": {"view": True}}}
        response = self.client.put("/api/settings/permissions/staff", json=payload, headers=self.headers(self.admins[0]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(has_permission(self.staff[0], "reports", "view"))
        self.assertFalse(has_permission(self.staff[1], "reports", "view"))
        self.assertEqual(RolePermission.query.filter_by(tenant_id=2, role="staff", page_key="reports", action="view").count(), 0)
        other = self.client.get("/api/settings/permissions", headers=self.headers(self.admins[1]))
        self.assertFalse(other.get_json()["permissions"]["staff"]["reports"]["view"])

    def test_custom_role_is_not_visible_or_editable_by_other_tenant(self):
        created = self.client.post("/api/employees/roles", json={"label": "Reviewer"}, headers=self.headers(self.admins[0]))
        self.assertEqual(created.status_code, 201)
        listing = self.client.get("/api/employees/roles", headers=self.headers(self.admins[1]))
        self.assertNotIn("reviewer", [role["key"] for role in listing.get_json()["roles"]])
        update = self.client.put("/api/employees/roles/reviewer", json={"description": "Changed"}, headers=self.headers(self.admins[1]))
        self.assertEqual(update.status_code, 404)
        same_name = self.client.post("/api/employees/roles", json={"label": "Reviewer"}, headers=self.headers(self.admins[1]))
        self.assertEqual(same_name.status_code, 201)
        self.assertEqual(Role.query.filter_by(key="reviewer").count(), 2)

    def test_delete_role_does_not_reassign_other_tenant(self):
        for tenant_id in (1, 2):
            db.session.add(Role(tenant_id=tenant_id, key="reviewer", label="Reviewer", is_active=1))
            db.session.add(RolePermission(tenant_id=tenant_id, role="reviewer", page_key="leads", action="view", allowed=1))
            self.staff[tenant_id - 1].role = "reviewer"
        db.session.commit()
        response = self.client.delete("/api/employees/roles/reviewer", headers=self.headers(self.admins[0]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["reassigned_users"], 1)
        db.session.expire_all()
        self.assertEqual(self.staff[0].role, "staff")
        self.assertEqual(self.staff[1].role, "reviewer")
        self.assertIsNotNone(Role.query.filter_by(tenant_id=2, key="reviewer").first())
        self.assertEqual(RolePermission.query.filter_by(tenant_id=2, role="reviewer").count(), 1)

    def test_foreign_role_cannot_be_deleted(self):
        db.session.add(Role(tenant_id=2, key="private", label="Private", is_active=1))
        db.session.commit()
        response = self.client.delete("/api/employees/roles/private", headers=self.headers(self.admins[0]))
        self.assertEqual(response.status_code, 404)
        self.assertIsNotNone(Role.query.filter_by(tenant_id=2, key="private").first())

    def test_auth_serializes_role_from_users_tenant_without_tenant_context(self):
        from routes.auth import auth_user
        for tenant_id in (1, 2):
            db.session.add(Role(tenant_id=tenant_id, key="reviewer", label=f"Reviewer {tenant_id}", is_active=1))
            db.session.add(RolePermission(tenant_id=tenant_id, role="reviewer", page_key="reports", action="view", allowed=int(tenant_id == 2)))
            self.staff[tenant_id - 1].role = "reviewer"
        db.session.commit()
        payload = auth_user(self.staff[1])
        self.assertEqual(payload["role_label"], "Reviewer 2")
        self.assertTrue(payload["permissions"]["reports"]["view"])

    def test_created_role_is_assignable_during_onboarding_and_controls_login_access(self):
        role_response = self.client.post("/api/employees/roles", headers=self.headers(self.admins[0]), json={
            "label": "Sales Reviewer",
            "description": "Reviews leads without changing them",
            "permissions": {
                "dashboard": {"view": True},
                "leads": {"view": True, "create": False, "update": False},
                "reports": {"view": True, "export": False},
            },
        })
        self.assertEqual(role_response.status_code, 201)
        self.assertEqual(role_response.get_json()["key"], "sales_reviewer")

        employee_response = self.client.post("/api/employees", headers=self.headers(self.admins[0]), json={
            "name": "New Reviewer",
            "phone": "+919000000099",
            "email": "new-reviewer@example.com",
            "branch": "Main",
            "department": "Sales",
            "role": "sales_reviewer",
            "password": "Tangerine!Orbit42",
            "confirm_password": "Tangerine!Orbit42",
        })
        self.assertEqual(employee_response.status_code, 201)
        self.assertEqual(employee_response.get_json()["role_key"], "sales_reviewer")

        roles_response = self.client.get("/api/employees/roles", headers=self.headers(self.admins[0]))
        role_keys = [role["key"] for role in roles_response.get_json()["roles"]]
        self.assertIn("sales_reviewer", role_keys)

        from routes.auth import auth_user
        employee = User.query.filter_by(tenant_id=1, email="new-reviewer@example.com").one()
        login_payload = auth_user(employee)
        self.assertEqual(login_payload["permission_role"], "sales_reviewer")
        self.assertEqual(login_payload["role_label"], "Sales Reviewer")
        self.assertTrue(login_payload["permissions"]["leads"]["view"])
        self.assertFalse(login_payload["permissions"]["leads"]["update"])
        self.assertTrue(login_payload["permissions"]["reports"]["view"])
        self.assertFalse(login_payload["permissions"]["reports"]["export"])

    def test_backfill_preserves_custom_users_and_tenant_permissions(self):
        from backfill_tenant_roles import backfill_tenant_roles
        db.session.add(Role(tenant_id=1, key="reviewer", label="Reviewer", is_active=1))
        db.session.add(RolePermission(tenant_id=1, role="reviewer", page_key="reports", action="view", allowed=1))
        db.session.add(RolePermission(tenant_id=2, role="reviewer", page_key="reports", action="view", allowed=0))
        self.staff[1].role = "reviewer"
        db.session.commit()
        self.assertEqual(backfill_tenant_roles(), 1)
        self.assertIsNotNone(Role.query.filter_by(tenant_id=2, key="reviewer").first())
        self.assertFalse(has_permission(self.staff[1], "reports", "view"))
        self.assertEqual(backfill_tenant_roles(), 0)
        self.assertEqual(Role.query.filter_by(tenant_id=2, key="reviewer").count(), 1)

    def test_role_update_stays_in_own_tenant_even_with_same_key(self):
        for tenant_id in (1, 2):
            db.session.add(Role(tenant_id=tenant_id, key="reviewer", label=f"Reviewer {tenant_id}", is_active=1))
        db.session.commit()
        response = self.client.put("/api/employees/roles/reviewer", headers=self.headers(self.admins[0]), json={"description": "Only tenant one"})
        self.assertEqual(response.status_code, 200)
        other = Role.query.filter_by(tenant_id=2, key="reviewer").first()
        self.assertIsNone(other.description)
        self.assertEqual(other.label, "Reviewer 2")


if __name__ == "__main__":
    unittest.main()
