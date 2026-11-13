import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-super-admin-secret-key-over-32"
os.environ["JWT_SECRET_KEY"] = "test-super-admin-jwt-key-over-32"

from flask_jwt_extended import create_access_token
from sqlalchemy import text

from app import create_app
from extensions import db
from models import ActivityLog, AuthSession, Lead, Tenant, User
from models.billing import CrmPaymentPageIntent, CrmSubscription, CrmUsageEvent
from services.billing_usage_service import record_usage


class SuperAdminTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        internal = Tenant(id=1, name="DigiDARA", slug="digidara", status="active",
                          plan_code="premium", subscription_status="exempt", billing_exempt=True)
        customer = Tenant(id=2, name="Customer Co", slug="customer-co", status="active",
                          plan_code="starter", subscription_status="active")
        db.session.add_all([internal, customer])
        db.session.flush()
        self.super_admin = User(tenant_id=1, name="Internal Admin", email="digidaratechnologies@gmail.com",
                                role="admin", is_active=1, email_verified_at=datetime.utcnow(), password_hash="x")
        self.customer_admin = User(tenant_id=2, name="Customer", email="customer@example.com",
                                   role="admin", is_active=1, email_verified_at=datetime.utcnow(), password_hash="x")
        db.session.add_all([self.super_admin, self.customer_admin])
        db.session.flush()
        db.session.add(CrmSubscription(tenant_id=2, plan_code="starter", status="active"))
        db.session.add(CrmPaymentPageIntent(
            tenant_id=2, user_id=self.customer_admin.id, email="customer@example.com",
            plan_code="premium", status="paid", razorpay_payment_id="pay_page_1",
            amount_paise=100, paid_at=datetime.utcnow(),
        ))
        record_usage(2, "ai", "request")
        db.session.commit()
        self.client = self.app.test_client()
        self.super_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.super_admin.id))}"}
        self.customer_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.customer_admin.id))}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_only_verified_internal_admin_can_list_all_tenants_and_emails(self):
        denied = self.client.get("/api/super-admin/tenants", headers=self.customer_headers)
        self.assertEqual(denied.status_code, 403)
        response = self.client.get("/api/super-admin/tenants", headers=self.super_headers)
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual({row["name"] for row in payload["tenants"]}, {"DigiDARA", "Customer Co"})
        customer = next(row for row in payload["tenants"] if row["id"] == 2)
        self.assertEqual(customer["emails"][0]["email"], "customer@example.com")
        self.assertEqual(customer["payment"]["plan_code"], "starter")
        self.assertEqual(customer["payment_page_purchase"]["razorpay_payment_id"], "pay_page_1")

    def test_super_admin_can_change_plan_expiration_and_suspend_without_extra_users(self):
        end = datetime.utcnow() + timedelta(days=45)
        response = self.client.patch("/api/super-admin/tenants/2", headers=self.super_headers, json={
            "plan_code": "pro", "subscription_status": "active",
            "current_period_end": end.isoformat(),
            "tenant_status": "suspended",
        })
        self.assertEqual(response.status_code, 200)
        tenant = db.session.get(Tenant, 2)
        self.assertEqual((tenant.plan_code, tenant.subscription_status, tenant.extra_user_count, tenant.status),
                         ("pro", "active", 0, "suspended"))

        rejected = self.client.patch("/api/super-admin/tenants/2", headers=self.super_headers,
                                     json={"extra_user_count": 1})
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(rejected.get_json()["code"], "EMPLOYEE_LIMIT_REACHED")

    def test_super_admin_can_grant_and_remove_exemption(self):
        response = self.client.patch("/api/super-admin/tenants/2", headers=self.super_headers,
                                     json={"billing_exempt": True, "billing_exemption_reason": "Partner workspace"})
        self.assertEqual(response.status_code, 200)
        tenant = db.session.get(Tenant, 2)
        self.assertTrue(tenant.billing_exempt)
        self.assertEqual((tenant.plan_code, tenant.subscription_status, tenant.current_period_end), ("business", "exempt", None))
        response = self.client.patch("/api/super-admin/tenants/2", headers=self.super_headers,
                                     json={"billing_exempt": False, "plan_code": "starter", "subscription_status": "active"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(db.session.get(Tenant, 2).billing_exempt)

    def test_super_admin_cannot_suspend_own_internal_tenant(self):
        response = self.client.patch("/api/super-admin/tenants/1", headers=self.super_headers,
                                     json={"tenant_status": "suspended"})
        self.assertEqual(response.status_code, 400)

    def test_super_admin_can_recycle_and_restore_tenant_with_all_data(self):
        response = self.client.delete("/api/super-admin/tenants/2", headers=self.super_headers)
        self.assertEqual(response.status_code, 200)
        tenant = db.session.get(Tenant, 2)
        self.assertEqual(tenant.status, "deleted")
        self.assertIsNotNone(tenant.deleted_at)

        blocked = self.client.get("/api/settings/company", headers=self.customer_headers)
        self.assertEqual(blocked.status_code, 401)
        listing = self.client.get("/api/super-admin/tenants", headers=self.super_headers).get_json()
        self.assertEqual([row["id"] for row in listing["deleted_tenants"]], [2])
        self.assertNotIn(2, [row["id"] for row in listing["tenants"]])

        response = self.client.post("/api/super-admin/tenants/2/restore", headers=self.super_headers)
        self.assertEqual(response.status_code, 200)
        tenant = db.session.get(Tenant, 2)
        self.assertEqual(tenant.status, "active")
        self.assertIsNone(tenant.deleted_at)
        self.assertIsNotNone(db.session.get(User, self.customer_admin.id))
        self.assertEqual(CrmPaymentPageIntent.query.filter_by(tenant_id=2).count(), 1)

    @patch("routes.account.notify")
    def test_permanent_delete_requires_recycle_and_exact_slug_then_allows_fresh_signup(self, notify):
        db.session.add(Lead(tenant_id=2, name="Disposable lead", phone="9000000000", service="CRM"))
        db.session.add(AuthSession(
            id="deleted-tenant-session", user_id=self.customer_admin.id,
            refresh_jti="deleted-tenant-refresh", expires_at=datetime.utcnow() + timedelta(days=1),
        ))
        db.session.commit()

        not_recycled = self.client.delete(
            "/api/super-admin/tenants/2/permanent", headers=self.super_headers,
            json={"confirm_slug": "customer-co"},
        )
        self.assertEqual(not_recycled.status_code, 409)
        self.client.delete("/api/super-admin/tenants/2", headers=self.super_headers)
        wrong_confirmation = self.client.delete(
            "/api/super-admin/tenants/2/permanent", headers=self.super_headers,
            json={"confirm_slug": "wrong"},
        )
        self.assertEqual(wrong_confirmation.status_code, 400)

        response = self.client.delete(
            "/api/super-admin/tenants/2/permanent", headers=self.super_headers,
            json={"confirm_slug": "customer-co"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(db.session.get(Tenant, 2))
        self.assertEqual(User.query.filter_by(tenant_id=2).count(), 0)
        self.assertEqual(Lead.query.filter_by(tenant_id=2).count(), 0)
        self.assertEqual(CrmSubscription.query.filter_by(tenant_id=2).count(), 0)
        self.assertEqual(CrmPaymentPageIntent.query.filter_by(tenant_id=2).count(), 0)
        self.assertEqual(CrmUsageEvent.query.filter_by(tenant_id=2).count(), 0)
        self.assertEqual(AuthSession.query.filter_by(id="deleted-tenant-session").count(), 0)
        audit = ActivityLog.query.filter_by(
            tenant_id=1, action="super_admin_permanently_deleted_tenant", entity_id=2,
        ).one()
        self.assertEqual(audit.entity_name, "Customer Co")
        db.session.expunge(self.customer_admin)

        signup = self.client.post("/api/auth/signup", json={
            "organization_name": "Customer Co",
            "full_name": "Customer Again",
            "email": "customer@example.com",
            "phone": "9876543210",
            "password": "NewPassword123!",
            "password_confirmation": "NewPassword123!",
            "accepted_terms": True,
        })
        self.assertEqual(signup.status_code, 201)
        replacement = User.query.filter_by(email="customer@example.com").one()
        self.assertTrue(db.session.get(Tenant, replacement.tenant_id).slug.startswith("customer-co-"))
        self.assertTrue(replacement.check_password("NewPassword123!"))
        notify.assert_called_once()

    def test_permanent_delete_cleans_legacy_google_signup_owner(self):
        db.session.execute(text("""
            CREATE TABLE google_signup_owners (
                id INTEGER PRIMARY KEY,
                provider_subject VARCHAR(255) NOT NULL UNIQUE,
                tenant_id INTEGER NOT NULL UNIQUE,
                FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
            )
        """))
        db.session.execute(text(
            "INSERT INTO google_signup_owners (id, provider_subject, tenant_id) VALUES (1, 'legacy-google-owner', 2)"
        ))
        db.session.commit()
        self.client.delete("/api/super-admin/tenants/2", headers=self.super_headers)
        response = self.client.delete(
            "/api/super-admin/tenants/2/permanent", headers=self.super_headers,
            json={"confirm_slug": "customer-co"},
        )
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        self.assertEqual(db.session.execute(text("SELECT COUNT(*) FROM google_signup_owners WHERE tenant_id = 2")).scalar(), 0)
        self.assertIsNone(db.session.get(Tenant, 2))

    def test_super_admin_cannot_recycle_own_internal_tenant(self):
        response = self.client.delete("/api/super-admin/tenants/1", headers=self.super_headers)
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
