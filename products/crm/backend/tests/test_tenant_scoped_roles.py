"""Roles and role permissions are per tenant.

Regression for a QA finding (2026-09-24): roles/role_permissions were global,
so an admin of tenant B could PUT /api/settings/permissions/staff and change
what tenant A's Staff users may do (their /api/leads/ went 200 -> 403), and two
tenants could not both define a custom role with the same name.
"""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-tenant-roles-secret"
os.environ["JWT_SECRET_KEY"] = "test-tenant-roles-jwt-secret-0123456789"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Role, RolePermission, Tenant, User
from permissions import ensure_tenant_roles, has_permission, serialize_permissions


class TenantScopedRolesTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=1, name="Tenant A", slug="tenant-a", status="active"),
            Tenant(id=2, name="Tenant B", slug="tenant-b", status="active"),
        ])
        db.session.flush()
        self.users = {}
        for key, tenant_id, email, role in (
            ("admin_a", 1, "admin@a.example", "admin"),
            ("staff_a", 1, "staff@a.example", "staff"),
            ("admin_b", 2, "admin@b.example", "admin"),
            ("staff_b", 2, "staff@b.example", "staff"),
        ):
            user = User(name=key, email=email, login_id=email, role=role, is_active=1, tenant_id=tenant_id, otp_enabled=0)
            user.set_password("Password@123")
            db.session.add(user)
            self.users[key] = user
        db.session.commit()
        self.headers = {
            key: {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
            for key, user in self.users.items()
        }
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_other_tenant_admin_cannot_change_this_tenants_staff_permissions(self):
        self.assertEqual(200, self.client.get("/api/leads/", headers=self.headers["staff_a"]).status_code)

        response = self.client.put("/api/settings/permissions/staff", headers=self.headers["admin_b"], json={"permissions": {}})
        self.assertEqual(200, response.status_code)

        # Tenant B lost access to leads (it asked for an empty matrix)...
        self.assertEqual(403, self.client.get("/api/leads/", headers=self.headers["staff_b"]).status_code)
        # ...tenant A did not notice a thing.
        self.assertEqual(200, self.client.get("/api/leads/", headers=self.headers["staff_a"]).status_code)
        self.assertTrue(has_permission(self.users["staff_a"], "leads", "view"))
        self.assertFalse(has_permission(self.users["staff_b"], "leads", "view"))

    def test_permission_rows_are_written_with_the_callers_tenant(self):
        self.client.put("/api/settings/permissions/staff", headers=self.headers["admin_b"], json={"permissions": {}})
        rows = RolePermission.query.filter_by(role="staff").all()
        self.assertTrue(rows)
        self.assertEqual({2}, {row.tenant_id for row in rows})

    def test_permissions_page_only_reports_this_tenants_user_counts(self):
        response = self.client.get("/api/settings/permissions", headers=self.headers["admin_a"])
        self.assertEqual(200, response.status_code)
        counts = {role["key"]: role["user_count"] for role in response.get_json()["roles"]}
        self.assertEqual({"admin": 1, "staff": 1}, {k: counts[k] for k in ("admin", "staff")})

    def test_two_tenants_can_define_a_custom_role_with_the_same_name(self):
        first = self.client.post("/api/employees/roles", headers=self.headers["admin_a"], json={"label": "Manager"})
        second = self.client.post("/api/employees/roles", headers=self.headers["admin_b"], json={"label": "Manager"})
        self.assertEqual(201, first.status_code)
        self.assertEqual(201, second.status_code)
        duplicate = self.client.post("/api/employees/roles", headers=self.headers["admin_a"], json={"label": "Manager"})
        self.assertEqual(409, duplicate.status_code)

    def test_a_tenant_cannot_see_or_edit_another_tenants_custom_role(self):
        self.client.post("/api/employees/roles", headers=self.headers["admin_a"], json={"label": "Closer"})
        listed = self.client.get("/api/employees/roles", headers=self.headers["admin_b"]).get_json()["roles"]
        self.assertNotIn("closer", {role["key"] for role in listed})
        edit = self.client.put("/api/employees/roles/closer", headers=self.headers["admin_b"], json={"description": "hijack"})
        self.assertEqual(404, edit.status_code)

    def test_custom_role_of_another_tenant_is_not_a_valid_role_here(self):
        self.client.post("/api/employees/roles", headers=self.headers["admin_a"], json={"label": "Closer"})
        response = self.client.put(
            f"/api/employees/{self.users['staff_b'].id}", headers=self.headers["admin_b"], json={"role": "closer"}
        )
        self.assertEqual(400, response.status_code)

    def test_new_tenant_gets_its_own_system_roles_and_default_permissions(self):
        db.session.add(Tenant(id=3, name="Tenant C", slug="tenant-c", status="active"))
        db.session.commit()
        self.assertTrue(ensure_tenant_roles(3))
        self.assertFalse(ensure_tenant_roles(3), "must be idempotent")
        keys = {role.key for role in Role.query.filter_by(tenant_id=3).all()}
        self.assertEqual({"admin", "staff"}, keys)
        # No permission rows yet: the documented Staff defaults apply.
        staff = serialize_permissions("staff", tenant_id=3)
        self.assertTrue(staff["leads"]["view"])
        self.assertFalse(staff["employees"]["view"])


class ConcurrentStartupSeedingTests(unittest.TestCase):
    """Found starting the Docker stack (backend x3 + follow-up + campaign
    workers boot together): every process tried to create a new tenant's
    roles and the losers crashed with `Duplicate entry '2-admin' for key
    'roles.uq_roles_tenant_key'`, raised from the query's autoflush."""

    setUp = TenantScopedRolesTestCase.setUp
    tearDown = TenantScopedRolesTestCase.tearDown

    def test_losing_the_race_at_commit_is_not_an_error(self):
        from sqlalchemy.exc import IntegrityError
        from unittest.mock import patch

        db.session.add(Tenant(id=3, name="Tenant C", slug="tenant-c", status="active"))
        db.session.commit()
        with patch.object(db.session, "commit", side_effect=IntegrityError("insert", {}, Exception("duplicate"))):
            self.assertFalse(ensure_tenant_roles(3))
        # the session is usable again (rolled back), and a later call still seeds
        self.assertTrue(ensure_tenant_roles(3))
        self.assertEqual({"admin", "staff"}, {role.key for role in Role.query.filter_by(tenant_id=3).all()})

    def test_losing_the_race_at_query_autoflush_is_not_an_error(self):
        from sqlalchemy.exc import IntegrityError
        from unittest.mock import MagicMock, patch

        db.session.add(Tenant(id=3, name="Tenant C", slug="tenant-c", status="active"))
        db.session.commit()
        broken = MagicMock()
        broken.query.filter_by.return_value.first.side_effect = IntegrityError("flush", {}, Exception("duplicate"))
        with patch("permissions.Role", broken):
            self.assertFalse(ensure_tenant_roles(3))
        self.assertTrue(ensure_tenant_roles(3))

    def test_startup_seeding_tolerates_a_tenant_seeded_by_another_process(self):
        from app import _seed_tenant_permissions
        from sqlalchemy.exc import IntegrityError
        from unittest.mock import patch

        tenant = Tenant.query.get(2)
        _seed_tenant_permissions(tenant)  # first "process" wins
        count = RolePermission.query.filter_by(tenant_id=2).count()
        self.assertGreater(count, 0)
        with patch.object(db.session, "commit", side_effect=IntegrityError("insert", {}, Exception("duplicate"))):
            _seed_tenant_permissions(tenant)  # loser: must not raise
        self.assertEqual(count, RolePermission.query.filter_by(tenant_id=2).count(), "no duplicates")


if __name__ == "__main__":
    unittest.main()
