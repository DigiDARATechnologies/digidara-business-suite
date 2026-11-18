import os
import unittest
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-employee-delete-secret"
os.environ["JWT_SECRET_KEY"] = "test-employee-delete-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import (
    AIInteraction, ActivityLog, AuthSession, Campaign, Customer, Lead, MessageLog, Notification,
    Role, RolePermission, SavedView, Task, Tenant, User, UserIdentity, WorkflowRule,
)
from sqlalchemy import text


class EmployeeDeletionTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active", extra_user_count=5, subscription_status="active"))
        db.session.flush()
        self.admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin.set_password("Admin@1234")
        self.employee = User(name="Delete Me", email="delete.me@example.com", role="staff", is_active=1, tenant_id=1)
        self.employee.set_password("Staff@1234")
        db.session.add_all([self.admin, self.employee])
        db.session.commit()
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_delete_deactivates_employee_and_preserves_historical_records(self):
        db.session.execute(text("PRAGMA foreign_keys = ON"))
        employee_id = self.employee.id
        lead = Lead(name="Owned Lead", phone="9000000301", service="Course", assigned_to=employee_id, tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        customer = Customer(
            lead_id=lead.id, name="Owned Customer", phone="9000000301", service="Course",
            assigned_to=employee_id, tenant_id=1,
        )
        task = Task(title="Owned Task", assigned_to=employee_id, created_by=employee_id, tenant_id=1)
        campaign = Campaign(
            name="Owned Campaign", channel="email", audience="leads", message_body="Hello",
            created_by=employee_id, tenant_id=1,
        )
        workflow = WorkflowRule(name="Owned Workflow", actions="[]", created_by=employee_id, tenant_id=1)
        db.session.add_all([
            customer, task, campaign, workflow,
            AuthSession(
                id="employee-delete-session", user_id=employee_id, refresh_jti="employee-delete-refresh",
                expires_at=datetime.utcnow() + timedelta(days=1),
            ),
            UserIdentity(
                tenant_id=1, user_id=employee_id, provider="google", issuer="https://accounts.google.com",
                provider_subject="employee-delete-subject", provider_email=self.employee.email, email_verified=1,
            ),
            ActivityLog(user_id=employee_id, action="updated lead", entity_type="lead", entity_id=lead.id, tenant_id=1),
            MessageLog(recipient_type="employee", recipient_id=employee_id, recipient_name="Delete Me", channel="WhatsApp", tenant_id=1),
            Notification(user_id=employee_id, title="Personal notification", tenant_id=1),
            SavedView(user_id=employee_id, module="leads", name="My view", filters="{}", tenant_id=1),
            AIInteraction(user_id=employee_id, prompt="My prompt", response="My response", tenant_id=1),
        ])
        db.session.commit()

        response = self.client.delete(f"/api/employees/{employee_id}", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        self.assertIn("deactivated", response.get_json()["message"])
        self.assertEqual(db.session.get(User, employee_id).is_active, 0)
        self.assertEqual(db.session.get(Lead, lead.id).assigned_to, employee_id)
        self.assertEqual(db.session.get(Customer, customer.id).assigned_to, employee_id)
        saved_task = db.session.get(Task, task.id)
        self.assertEqual(saved_task.assigned_to, employee_id)
        self.assertEqual(saved_task.created_by, employee_id)
        self.assertEqual(db.session.get(Campaign, campaign.id).created_by, employee_id)
        self.assertEqual(db.session.get(WorkflowRule, workflow.id).created_by, employee_id)
        self.assertEqual(ActivityLog.query.filter_by(action="updated lead").one().user_id, employee_id)
        self.assertEqual(MessageLog.query.filter_by(recipient_type="employee", recipient_id=employee_id).count(), 1)
        self.assertEqual(Notification.query.filter_by(user_id=employee_id).count(), 1)
        self.assertEqual(SavedView.query.filter_by(user_id=employee_id).count(), 1)
        self.assertEqual(AIInteraction.query.filter_by(user_id=employee_id).count(), 1)
        self.assertIsNotNone(AuthSession.query.filter_by(user_id=employee_id).one().revoked_at)
        self.assertEqual(UserIdentity.query.filter_by(user_id=employee_id).count(), 1)

    def test_employee_cannot_delete_own_account(self):
        response = self.client.delete(f"/api/employees/{self.admin.id}", headers=self.headers)

        self.assertEqual(response.status_code, 400)
        self.assertIsNotNone(db.session.get(User, self.admin.id))

    def test_only_admin_cannot_deactivate_self_with_numeric_zero(self):
        response = self.client.put(
            f"/api/employees/{self.admin.id}",
            json={"is_active": 0},
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("cannot deactivate", response.get_json()["message"].lower())
        self.assertEqual(db.session.get(User, self.admin.id).is_active, 1)

    def test_employee_edit_updates_all_account_fields_and_password(self):
        response = self.client.put(
            f"/api/employees/{self.employee.id}",
            json={
                "name": "Updated Employee",
                "email": "updated.employee@example.com",
                "login_id": "updated.employee",
                "phone": "+919876540000",
                "branch": "Chennai",
                "department": "Support",
                "password": "Velvet!Harbor2026",
                "confirm_password": "Velvet!Harbor2026",
            },
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        saved = db.session.get(User, self.employee.id)
        self.assertEqual(saved.name, "Updated Employee")
        self.assertEqual(saved.email, "updated.employee@example.com")
        self.assertEqual(saved.login_id, "updated.employee")
        self.assertEqual(saved.phone, "+919876540000")
        self.assertEqual(saved.branch, "Chennai")
        self.assertEqual(saved.department, "Support")
        self.assertTrue(saved.check_password("Velvet!Harbor2026"))

    def test_employee_edit_rejects_duplicate_email_and_login_id(self):
        second = User(
            name="Second Employee", email="second@example.com", login_id="second",
            role="staff", is_active=1, tenant_id=1,
        )
        second.set_password("Staff@1234")
        self.employee.login_id = "first"
        db.session.add(second)
        db.session.commit()

        duplicate_email = self.client.put(
            f"/api/employees/{self.employee.id}",
            json={"email": second.email}, headers=self.headers,
        )
        duplicate_login = self.client.put(
            f"/api/employees/{self.employee.id}",
            json={"login_id": second.login_id}, headers=self.headers,
        )

        self.assertEqual(duplicate_email.status_code, 409)
        self.assertEqual(duplicate_login.status_code, 409)

    def test_cannot_create_second_role_for_email_registered_in_another_company(self):
        other_tenant = Tenant(name="Other Tenant", slug="other-tenant", status="active")
        db.session.add_all([
            other_tenant,
            Role(tenant_id=1, key="admin", label="Administrator", is_system=1, is_active=1),
        ])
        db.session.flush()
        existing = User(name="Existing User", email="existing@example.com", role="staff", tenant_id=other_tenant.id)
        existing.set_password("Staff@1234")
        db.session.add(existing)
        db.session.commit()

        response = self.client.post(
            "/api/employees/",
            json={
                "name": "Existing User",
                "phone": "+919876543210",
                "email": "existing@example.com",
                "branch": "Main",
                "department": "Sales",
                "role": "admin",
                "password": "Tangerine!Orbit42",
                "confirm_password": "Tangerine!Orbit42",
            },
            headers=self.headers,
        )

        self.assertEqual(409, response.status_code)
        self.assertIn("already has a CRM account", response.get_json()["message"])
        self.assertEqual(1, User.query.filter_by(email="existing@example.com").count())

    def test_delete_custom_role_removes_database_records_and_reassigns_users(self):
        role = Role(tenant_id=1, key="sales_manager", label="Sales Manager", is_system=0, is_active=1)
        self.employee.role = role.key
        db.session.add_all([
            role,
            RolePermission(tenant_id=1, role=role.key, page_key="leads", action="view", allowed=1),
        ])
        db.session.commit()

        response = self.client.delete("/api/employees/roles/sales_manager", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        self.assertIn("permanently deleted", response.get_json()["message"])
        self.assertEqual(response.get_json()["reassigned_users"], 1)
        self.assertIsNone(Role.query.filter_by(key="sales_manager").first())
        self.assertEqual(RolePermission.query.filter_by(role="sales_manager").count(), 0)
        self.assertEqual(db.session.get(User, self.employee.id).role, "staff")

    def test_system_role_cannot_be_deleted(self):
        db.session.add(Role(tenant_id=1, key="admin", label="Administrator", is_system=1, is_active=1))
        db.session.commit()

        response = self.client.delete("/api/employees/roles/admin", headers=self.headers)

        self.assertEqual(response.status_code, 400)
        self.assertIsNotNone(Role.query.filter_by(key="admin").first())


if __name__ == "__main__":
    unittest.main()
