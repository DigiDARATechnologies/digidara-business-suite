import os
import unittest
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-subscription-secret-key-over-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-subscription-jwt-key-over-32-bytes"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import AccountToken, CrmTenantUsage, Customer, Lead, Tenant, User
from services.account_capacity_service import capacity_snapshot, require_employee_slot, require_role_assignment
from services.entitlement_service import EntitlementError, get_effective_entitlements, has_feature
from services.plan_service import start_trial
from services.subscription_catalog import CATALOGUE_VERSION, PLANS, PLAN_DEFINITIONS
from services.usage_meter_service import commit, period_for, release, reserve, usage_summary


class SubscriptionEntitlementTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, GROQ_API_KEY="")
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        self.tenant = Tenant(
            id=1,
            name="Catalogue Tenant",
            slug="catalogue-tenant",
            status="active",
            plan_code="starter",
            entitlement_version=CATALOGUE_VERSION,
            subscription_status="active",
            subscription_started_at=datetime.utcnow(),
            current_period_end=datetime.utcnow() + timedelta(days=30),
        )
        db.session.add(self.tenant)
        db.session.flush()
        self.admin = User(
            tenant_id=1,
            name="Owner",
            email="owner@example.com",
            role="admin",
            is_primary_admin=True,
            is_active=1,
        )
        self.admin.set_password("Password@123")
        db.session.add(self.admin)
        db.session.commit()
        self.client = self.app.test_client()
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_catalogue_has_four_fixed_capacity_plans_and_prices(self):
        table = {row["code"]: row for row in PLAN_DEFINITIONS}
        self.assertEqual(list(table), ["starter", "growth", "pro", "business"])
        self.assertEqual(
            [(row["monthly_price_paise"], row["annual_price_paise"]) for row in PLAN_DEFINITIONS],
            [(99900, 999000), (299900, 2999000), (699900, 6999000), (1499900, 14999000)],
        )
        self.assertTrue(all(row["limits"]["admins"] == 1 for row in PLAN_DEFINITIONS))
        self.assertTrue(all(row["limits"]["employees"] == 1 for row in PLAN_DEFINITIONS))
        self.assertTrue(all(row["limits"]["active_users"] == 2 for row in PLAN_DEFINITIONS))

    def test_plan_feature_boundaries(self):
        self.assertFalse(has_feature(self.tenant, "campaigns.manage"))
        self.tenant.plan_code = "growth"
        self.assertTrue(has_feature(self.tenant, "campaigns.manage"))
        self.assertFalse(has_feature(self.tenant, "customers.customer_360"))
        self.assertFalse(has_feature(self.tenant, "ai.assistant"))
        self.tenant.plan_code = "pro"
        self.assertTrue(has_feature(self.tenant, "customers.customer_360"))
        self.assertTrue(has_feature(self.tenant, "ai.assistant"))
        self.assertFalse(has_feature(self.tenant, "ai.confirmed_actions"))
        self.tenant.plan_code = "business"
        self.assertTrue(has_feature(self.tenant, "ai.confirmed_actions"))

    def test_new_trial_is_seven_day_growth(self):
        tenant = Tenant(name="New", slug="new", status="active")
        start_trial(tenant)
        self.assertEqual((tenant.entitlement_version, tenant.plan_code, tenant.subscription_status), (CATALOGUE_VERSION, "growth", "trialing"))
        remaining = tenant.current_period_end - datetime.utcnow()
        self.assertGreater(remaining, timedelta(days=6, hours=23))
        self.assertLessEqual(remaining, timedelta(days=7))

    def test_pending_invitation_reserves_employee_slot_and_expiry_releases_it(self):
        employee = User(
            tenant_id=1, name="Invitee", email="invitee@example.com", role="staff",
            signup_method="invite", is_active=0, email_verification_required=True,
        )
        employee.set_password("Password@123")
        db.session.add(employee)
        db.session.flush()
        token = AccountToken(
            tenant_id=1, user_id=employee.id, token_hash="a" * 64, email_hash="b" * 64,
            purpose="invite", expires_at=datetime.utcnow() + timedelta(hours=1),
        )
        db.session.add(token)
        db.session.commit()

        self.assertFalse(capacity_snapshot(1)["can_add_employee"])
        with self.assertRaises(EntitlementError) as raised:
            require_employee_slot(1)
        self.assertEqual(raised.exception.code, "EMPLOYEE_LIMIT_REACHED")

        token.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()
        self.assertTrue(capacity_snapshot(1)["can_add_employee"])

    def test_primary_admin_cannot_be_deleted(self):
        response = self.client.delete(f"/api/employees/{self.admin.id}", headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "PRIMARY_ADMIN_PROTECTED")
        self.assertIsNotNone(db.session.get(User, self.admin.id))

    def test_ai_credit_reservations_are_idempotent_and_limited(self):
        first = reserve(1, "ai_credits", 100, "test", "same-key", created_by=self.admin.id)
        commit(first)
        db.session.commit()
        duplicate = reserve(1, "ai_credits", 100, "test", "same-key", created_by=self.admin.id)
        commit(duplicate)
        db.session.commit()
        self.assertEqual(usage_summary(1, "ai_credits")["used"], 100)
        self.assertEqual(CrmTenantUsage.query.count(), 1)
        with self.assertRaises(EntitlementError) as raised:
            reserve(1, "ai_credits", 1, "test", "new-key", created_by=self.admin.id)
        self.assertEqual(raised.exception.code, "AI_CREDIT_LIMIT_REACHED")

    def test_effective_entitlements_are_serializable(self):
        payload = get_effective_entitlements(1)
        self.assertEqual(payload["plan_code"], "starter")
        self.assertIn("dashboard.view", payload["features"])
        self.assertEqual(payload["limits"]["records"], 5000)

    def test_direct_api_plan_gates_cannot_be_bypassed(self):
        response = self.client.get("/api/campaigns/", headers=self.headers)
        self.assertEqual(response.status_code, 402)
        self.assertEqual(response.get_json()["code"], "FEATURE_NOT_INCLUDED")

        self.tenant.plan_code = "growth"
        db.session.commit()
        self.assertEqual(self.client.get("/api/campaigns/", headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get("/api/ai-chat/capabilities", headers=self.headers).status_code, 402)

        self.tenant.plan_code = "pro"
        db.session.commit()
        self.assertEqual(self.client.get("/api/ai-chat/capabilities", headers=self.headers).status_code, 200)

    def test_customer_360_is_pro_only_at_the_api(self):
        lead = Lead(tenant_id=1, name="Lead", phone="9000000001", service="CRM", assigned_to=self.admin.id)
        db.session.add(lead)
        db.session.flush()
        customer = Customer(tenant_id=1, lead_id=lead.id, name="Customer", phone=lead.phone, service="CRM", assigned_to=self.admin.id)
        db.session.add(customer)
        db.session.commit()

        self.tenant.plan_code = "growth"
        db.session.commit()
        response = self.client.get(f"/api/customers/{customer.id}/360", headers=self.headers)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["code"], "FEATURE_NOT_INCLUDED")

        self.tenant.plan_code = "pro"
        db.session.commit()
        self.assertEqual(self.client.get(f"/api/customers/{customer.id}/360", headers=self.headers).status_code, 200)

    def test_starter_cannot_configure_growth_gmail_integration(self):
        response = self.client.put(
            "/api/settings/integrations", headers=self.headers,
            json={"provider": "gmail", "gmail_address": "team@example.com", "gmail_app_password": "secret"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["code"], "FEATURE_NOT_INCLUDED")

    def test_expired_catalogue_subscription_returns_structured_error(self):
        self.tenant.subscription_status = "expired"
        self.tenant.current_period_end = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()
        response = self.client.post("/api/leads/", headers=self.headers, json={})
        self.assertEqual(response.status_code, 402)
        self.assertEqual(response.get_json()["code"], "SUBSCRIPTION_EXPIRED")

    def test_active_employee_and_primary_admin_capacity_are_enforced_on_every_plan(self):
        employee = User(tenant_id=1, name="Employee", email="employee@example.com", role="staff", is_active=1)
        employee.set_password("Password@123")
        db.session.add(employee)
        db.session.commit()

        for plan_code in ("starter", "growth", "pro", "business"):
            self.tenant.plan_code = plan_code
            db.session.commit()
            with self.assertRaises(EntitlementError) as employee_error:
                require_employee_slot(1)
            self.assertEqual(employee_error.exception.code, "EMPLOYEE_LIMIT_REACHED")
            with self.assertRaises(EntitlementError) as admin_error:
                require_role_assignment(1, "admin")
            self.assertEqual(admin_error.exception.code, "EMPLOYEE_LIMIT_REACHED")

    def test_record_limit_and_failed_reservations_do_not_consume_usage(self):
        original_limit = PLANS["starter"]["limits"]["records"]
        PLANS["starter"]["limits"]["records"] = 1
        try:
            db.session.add(Lead(tenant_id=1, name="Existing", phone="9000000002", service="CRM"))
            db.session.commit()
            with self.assertRaises(EntitlementError) as raised:
                reserve(1, "records", 1, "lead_create", "over-record-limit", created_by=self.admin.id)
            self.assertEqual(raised.exception.code, "RESOURCE_LIMIT_REACHED")
        finally:
            db.session.rollback()
            PLANS["starter"]["limits"]["records"] = original_limit

        held = reserve(1, "ai_credits", 5, "assistant_question", "failed-ai", created_by=self.admin.id)
        release(held)
        db.session.commit()
        self.assertEqual(usage_summary(1, "ai_credits")["used"], 0)
        self.assertEqual(usage_summary(1, "ai_credits")["reserved"], 0)

    def test_campaign_contact_deduction_is_idempotent_and_resets_monthly(self):
        self.tenant.plan_code = "growth"
        db.session.commit()
        first = reserve(1, "campaign_contacts", 1, "campaign_contact_attempt", "month-phone")
        commit(first)
        duplicate = reserve(1, "campaign_contacts", 1, "campaign_contact_attempt", "month-phone")
        commit(duplicate)
        db.session.commit()
        self.assertEqual(usage_summary(1, "campaign_contacts")["used"], 1)
        this_start, this_end = period_for("campaign_contacts", datetime(2026, 11, 13))
        next_start, _ = period_for("campaign_contacts", datetime(2026, 12, 1))
        self.assertEqual((this_start, this_end, next_start), (datetime(2026, 11, 1), datetime(2026, 12, 1), datetime(2026, 12, 1)))


if __name__ == "__main__":
    unittest.main()
