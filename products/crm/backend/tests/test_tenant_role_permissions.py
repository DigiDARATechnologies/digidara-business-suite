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
            Tenant(id=1, name="One", slug="one", status="active"),
            Tenant(id=2, name="Two", slug="two", status="active"),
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


if __name__ == "__main__":
    unittest.main()
