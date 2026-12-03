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

import base64
from argon2 import PasswordHasher

UNLOCK_USERNAME = "dd-console"
UNLOCK_PASSWORD = "Console#Pass-2026x"
UNLOCK_HASH_B64 = base64.b64encode(PasswordHasher().hash(UNLOCK_PASSWORD).encode()).decode()


class SuperAdminFixture(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, SUPER_ADMIN_USERNAME=UNLOCK_USERNAME,
                               SUPER_ADMIN_PASSWORD_HASH_B64=UNLOCK_HASH_B64)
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
        # Signed in as the shared company login only; the console is still locked.
        self.company_login_headers = dict(self.super_headers)
        unlocked = self.client.post("/api/super-admin/unlock", headers=self.super_headers,
                                    json={"username": UNLOCK_USERNAME, "password": UNLOCK_PASSWORD})
        assert unlocked.status_code == 200, unlocked.get_data(as_text=True)
        self.super_headers = {**self.super_headers, "X-Super-Admin-Unlock": unlocked.get_json()["token"]}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()


class SuperAdminTestCase(SuperAdminFixture):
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


class SuperAdminUnlockTestCase(SuperAdminFixture):
    """Second-credential lock on top of the shared DigiDARA company login."""

    ENDPOINTS = ("/api/super-admin/tenants", "/api/super-admin/overview",
                 "/api/super-admin/tenant-list", "/api/super-admin/tenants/2")

    def _unlock(self, username=UNLOCK_USERNAME, password=UNLOCK_PASSWORD, headers=None):
        return self.client.post("/api/super-admin/unlock", headers=headers or self.company_login_headers,
                                json={"username": username, "password": password})

    def test_company_login_alone_cannot_read_tenant_or_payment_data(self):
        for url in self.ENDPOINTS:
            response = self.client.get(url, headers=self.company_login_headers)
            self.assertEqual(response.status_code, 403, url)
            self.assertEqual(response.get_json()["code"], "super_admin_locked")
            self.assertNotIn("customer@example.com", response.get_data(as_text=True))

    def test_unauthenticated_and_tenant_users_are_refused_everywhere(self):
        for url in self.ENDPOINTS + ("/api/super-admin/session",):
            self.assertEqual(self.client.get(url).status_code, 401, url)
            self.assertEqual(self.client.get(url, headers=self.customer_headers).status_code, 403, url)
        # A customer admin cannot unlock even with the right second password.
        self.assertEqual(self._unlock(headers=self.customer_headers).status_code, 403)
        # A valid unlock token is useless with someone else's login.
        stolen = {**self.customer_headers, "X-Super-Admin-Unlock": self.super_headers["X-Super-Admin-Unlock"]}
        self.assertEqual(self.client.get("/api/super-admin/overview", headers=stolen).status_code, 403)

    def test_unverified_or_other_email_internal_accounts_are_refused(self):
        self.super_admin.email_verification_required = True
        self.super_admin.email_verified_at = None
        db.session.commit()
        self.assertEqual(self.client.get("/api/super-admin/overview", headers=self.super_headers).status_code, 403)
        self.super_admin.email_verified_at = datetime.utcnow()
        self.super_admin.email = "staff@another-company.example"
        db.session.commit()
        self.assertEqual(self.client.get("/api/super-admin/overview", headers=self.super_headers).status_code, 403)

    def test_wrong_credentials_are_rejected_audited_and_rate_limited(self):
        self.assertEqual(self._unlock(password="wrong-password").status_code, 400)
        self.assertEqual(self._unlock(username="admin").status_code, 400)
        self.assertEqual(ActivityLog.query.filter_by(action="super_admin_unlock_failed").count(), 2)
        for _ in range(3):
            self._unlock(password="wrong-password")
        blocked = self._unlock()  # Even the right password waits after 5 failures.
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(ActivityLog.query.filter_by(action="super_admin_unlocked").count(), 1)  # setUp only

    def test_successful_unlocks_do_not_lock_out_the_shared_login(self):
        for _ in range(8):
            self.assertEqual(self._unlock().status_code, 200)

    def test_unlock_expires_and_password_change_revokes_it(self):
        import time

        token = self.super_headers["X-Super-Admin-Unlock"]
        time.sleep(1.1)
        with patch("services.super_admin_service.unlock_minutes", return_value=0):
            # max_age 0: a token issued a second ago has expired.
            self.assertEqual(self.client.get("/api/super-admin/overview", headers=self.super_headers).status_code, 403)
        self.assertEqual(self.client.get("/api/super-admin/overview", headers=self.super_headers).status_code, 200)
        self.app.config["SUPER_ADMIN_PASSWORD_HASH_B64"] = base64.b64encode(
            PasswordHasher().hash("Another#Pass-2026").encode()).decode()
        stale = {**self.company_login_headers, "X-Super-Admin-Unlock": token}
        self.assertEqual(self.client.get("/api/super-admin/overview", headers=stale).status_code, 403)

    def test_console_stays_locked_when_not_configured(self):
        self.app.config["SUPER_ADMIN_PASSWORD_HASH_B64"] = ""
        self.assertEqual(self._unlock().status_code, 503)
        self.assertEqual(self.client.get("/api/super-admin/overview", headers=self.super_headers).status_code, 403)
        session = self.client.get("/api/super-admin/session", headers=self.company_login_headers).get_json()
        self.assertEqual((session["configured"], session["unlocked"]), (False, False))

    def test_session_reports_lock_state(self):
        locked = self.client.get("/api/super-admin/session", headers=self.company_login_headers).get_json()
        unlocked = self.client.get("/api/super-admin/session", headers=self.super_headers).get_json()
        self.assertEqual((locked["unlocked"], unlocked["unlocked"], unlocked["unlock_minutes"]), (False, True, 30))

    def test_me_endpoint_does_not_flag_tenant_users(self):
        me = self.client.get("/api/auth/me", headers=self.customer_headers).get_json()
        self.assertFalse(me.get("is_super_admin"))
        self.assertNotIn("Customer Co", str(me.get("tenants", "")))


class SuperAdminDashboardTestCase(SuperAdminFixture):
    """Read-only Dashboard and Tenant Details endpoints."""

    def _add_tenant(self, tenant_id, name, **fields):
        tenant = Tenant(id=tenant_id, name=name, slug=name.lower().replace(" ", "-"), status="active", **fields)
        db.session.add(tenant)
        db.session.flush()
        db.session.add(User(tenant_id=tenant_id, name=f"{name} Owner", email=f"owner{tenant_id}@example.com",
                            role="admin", is_active=1, password_hash="x", last_login=datetime(2026, 11, 1)))
        db.session.commit()

    def test_overview_counts_paid_trial_expired_and_recorded_revenue(self):
        self._add_tenant(3, "Trial Co", plan_code="premium", subscription_status="trialing",
                         current_period_end=datetime.utcnow() + timedelta(days=5))
        self._add_tenant(4, "Lapsed Co", plan_code="starter", subscription_status="expired",
                         current_period_end=datetime.utcnow() - timedelta(days=1))
        data = self.client.get("/api/super-admin/overview", headers=self.super_headers).get_json()
        totals = data["totals"]
        self.assertEqual((totals["tenants"], totals["paid"], totals["trial"], totals["expired"], totals["exempt"]),
                         (4, 1, 1, 1, 1))
        self.assertEqual(totals["users"], 4)
        self.assertEqual((data["revenue"]["recorded_paise"], data["revenue"]["recorded_payments"]), (100, 1))
        self.assertEqual([row["name"] for row in data["recently_paid"]], ["Customer Co"])
        self.assertEqual(len(data["new_tenants_by_month"]), 12)

    def test_tenant_list_filters_searches_sorts_and_paginates(self):
        for index in range(3, 9):
            self._add_tenant(index, f"Trial {index}", plan_code="premium", subscription_status="trialing",
                             current_period_end=datetime.utcnow() + timedelta(days=5))
        url = "/api/super-admin/tenant-list"
        paid = self.client.get(f"{url}?status=paid", headers=self.super_headers).get_json()
        self.assertEqual([row["name"] for row in paid["items"]], ["Customer Co"])
        row = paid["items"][0]
        self.assertEqual((row["owner"]["email"], row["payment_category"], row["users"], row["paid_total_paise"]),
                         ("customer@example.com", "paid", 1, 100))
        self.assertIsNotNone(row["paid_at"])
        page = self.client.get(f"{url}?status=trial&per_page=5&page=2&sort=name&order=asc",
                               headers=self.super_headers).get_json()
        self.assertEqual((page["total"], page["pages"], [r["name"] for r in page["items"]]), (6, 2, ["Trial 8"]))
        found = self.client.get(f"{url}?search=owner5@", headers=self.super_headers).get_json()
        self.assertEqual([r["id"] for r in found["items"]], [5])
        self.assertEqual(self.client.get(f"{url}?plan=starter", headers=self.super_headers).get_json()["total"], 1)
        self.assertEqual(self.client.get(f"{url}?from=2999-01-01", headers=self.super_headers).get_json()["total"], 0)

    def test_tenant_detail_includes_payment_history(self):
        data = self.client.get("/api/super-admin/tenants/2", headers=self.super_headers).get_json()
        self.assertEqual(data["summary"]["payment_category"], "paid")
        self.assertEqual(data["payment_page_purchases"][0]["razorpay_payment_id"], "pay_page_1")
        self.assertEqual(data["subscriptions"][0]["plan_code"], "starter")
        self.assertEqual(data["emails"][0]["email"], "customer@example.com")
        self.assertEqual(self.client.get("/api/super-admin/tenants/999", headers=self.super_headers).status_code, 404)


if __name__ == "__main__":
    unittest.main()
