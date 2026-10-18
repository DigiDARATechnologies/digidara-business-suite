import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-admin-notification-secret"
os.environ["JWT_SECRET_KEY"] = "test-admin-notification-jwt-secret"

from flask import g
from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Notification, Tenant, User
from routes.utils import log_activity
from services.notification_service import notify_user_and_admins


class AdminNotificationTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=1, name="Tenant One", slug="tenant-one", status="active"),
            Tenant(id=2, name="Tenant Two", slug="tenant-two", status="active"),
        ])
        db.session.flush()
        self.admin_one = User(name="Admin One", email="admin1@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin_two = User(name="Admin Two", email="admin2@example.com", role="admin", is_active=1, tenant_id=1)
        self.staff = User(name="Staff", email="staff@example.com", role="staff", is_active=1, tenant_id=1)
        self.inactive_admin = User(name="Inactive", email="inactive@example.com", role="admin", is_active=0, tenant_id=1)
        self.other_admin = User(name="Other Admin", email="other@example.com", role="admin", is_active=1, tenant_id=2)
        for user in (self.admin_one, self.admin_two, self.staff, self.inactive_admin, self.other_admin):
            user.set_password("Password@123")
            db.session.add(user)
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def headers(self, user):
        return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}

    def test_operational_notification_reaches_target_and_all_active_tenant_admins(self):
        notify_user_and_admins(self.staff.id, 1, "task_assigned", "New task", "Follow up today")
        db.session.commit()

        recipients = {row.user_id for row in Notification.query.filter_by(tenant_id=1).all()}
        self.assertEqual(recipients, {self.admin_one.id, self.admin_two.id, self.staff.id})
        self.assertNotIn(self.inactive_admin.id, recipients)
        self.assertEqual(Notification.query.filter_by(tenant_id=2).count(), 0)

    def test_each_recipient_has_independent_read_state(self):
        notify_user_and_admins(self.staff.id, 1, "task_assigned", "New task", "Follow up today")
        db.session.commit()
        staff_notification = Notification.query.filter_by(user_id=self.staff.id).one()

        response = self.client.post(
            f"/api/notifications/{staff_notification.id}/read",
            headers=self.headers(self.staff),
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Notification.query.filter_by(user_id=self.staff.id).one().is_read)
        self.assertFalse(Notification.query.filter_by(user_id=self.admin_one.id).one().is_read)
        self.assertFalse(Notification.query.filter_by(user_id=self.admin_two.id).one().is_read)

    def test_admin_bell_lists_its_own_copy_only(self):
        notify_user_and_admins(self.staff.id, 1, "task_assigned", "New task", "Follow up today")
        db.session.commit()

        response = self.client.get("/api/notifications?limit=30", headers=self.headers(self.admin_two))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()), 1)
        self.assertEqual(response.get_json()[0]["title"], "New task")

    def test_staff_activity_reaches_admins_without_entering_staff_inbox(self):
        with self.app.test_request_context():
            g.tenant_id = 1
            log_activity(self.staff.id, "lead_created", "lead", 42, "Prospect One")
            db.session.commit()

        recipients = {
            row.user_id
            for row in Notification.query.filter_by(type="admin_activity_lead", tenant_id=1).all()
        }
        self.assertEqual(recipients, {self.admin_one.id, self.admin_two.id})
        self.assertNotIn(self.staff.id, recipients)
        self.assertEqual(Notification.query.filter_by(tenant_id=2).count(), 0)

    def test_successful_staff_login_notifies_tenant_admins_once(self):
        self.staff.login_id = "staff"
        self.staff.otp_enabled = 0
        db.session.commit()

        response = self.client.post("/api/auth/login", json={
            "email": "staff",
            "password": "Password@123",
            "login_type": "staff",
            "tenant_slug": "tenant-one",
        })

        self.assertEqual(response.status_code, 200, response.get_json())
        recipients = {
            row.user_id
            for row in Notification.query.filter_by(type="staff_login", tenant_id=1).all()
        }
        self.assertEqual(recipients, {self.admin_one.id, self.admin_two.id})
        self.assertNotIn(self.staff.id, recipients)


if __name__ == "__main__":
    unittest.main()
