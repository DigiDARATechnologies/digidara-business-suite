"""CRM plans: catalogue, trial, feature/limit enforcement, read-only, webhook."""
import hashlib
import hmac
import json
import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-billing-secret-key-over-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-billing-jwt-key-over-32-bytes!!"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Notification, Tenant, User, WorkflowRule
from models.billing import CrmPaymentPageIntent, CrmPlan, CrmSubscription, CrmUsageEvent
from services import plan_service
from services.billing_usage_service import record_usage


class BillingTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, GROQ_API_KEY="")
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        self.tenant = Tenant(id=7, name="DigiDARA", slug="digidara", status="active")
        db.session.add(self.tenant)
        db.session.flush()
        self.admin = User(name="Owner", email="owner@example.com", role="admin", is_active=1, tenant_id=7)
        self.admin.set_password("Password@123")
        db.session.add(self.admin)
        db.session.commit()
        self.client = self.app.test_client()
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def _plan(self, code, status="active", ends_in_days=20):
        self.tenant.plan_code = code
        self.tenant.subscription_status = status
        self.tenant.current_period_end = datetime.utcnow() + timedelta(days=ends_in_days)
        db.session.commit()

    def test_catalogue_matches_the_approved_prices(self):
        table = {
            p["code"]: (p["name"], p["price_paise"] // 100, p["users"], p["sources"], p["workflows"], p["extra_user_paise"] // 100)
            for p in plan_service.PLAN_CATALOG
        }
        self.assertEqual(table, {
            "starter": ("Basic", 799, 1, 1, 0, 799),
            "pro": ("Pro", 2499, 1, 3, 10, 2499),
            "premium": ("Premium", 4999, 1, 10, 50, 4999),
        })

    def test_every_rule_points_at_a_real_route(self):
        endpoints = {rule.endpoint for rule in self.app.url_map.iter_rules()}
        self.assertEqual(set(plan_service.ENDPOINT_RULES) - endpoints, set())

    def test_uninitialized_workspace_gets_a_bounded_premium_trial(self):
        current = plan_service.state(self.tenant)
        self.assertEqual(current["status"], "trialing")
        self.assertFalse(current["read_only"])
        self.assertEqual(current["limits"]["users"], 1)
        self.assertTrue(current["limits"]["ai_chat"])
        self.assertIsNotNone(current["period_end"])

    def test_internal_exemption_is_unlimited_and_never_expires(self):
        self.tenant.billing_exempt = True
        self.tenant.billing_exemption_reason = "Verified DigiDARA company workspace"
        self.tenant.subscription_status = "expired"
        self.tenant.current_period_end = datetime.utcnow() - timedelta(days=1)
        current = plan_service.state(self.tenant)
        self.assertEqual((current["status"], current["read_only"], current["limits"]["users"]), ("exempt", False, None))

    def test_expired_plan_is_unavailable_to_background_workers(self):
        self._plan("pro", status="active", ends_in_days=-1)
        self.assertFalse(plan_service.available(self.tenant, "workflows"))
        self.assertFalse(plan_service.available(self.tenant, "campaigns"))
        self.assertFalse(plan_service.available(self.tenant, "ai_scoring"))

    def test_new_workspace_gets_a_7_day_growth_trial(self):
        tenant = Tenant(name="New", slug="new", status="active")
        plan_service.start_trial(tenant)
        current = plan_service.state(tenant)
        self.assertEqual((tenant.plan_code, current["status"], current["limits"]["users"], current["limits"]["ai_chat"]), ("growth", "trialing", 2, False))
        remaining = tenant.current_period_end - datetime.utcnow()
        self.assertGreater(remaining.total_seconds(), 6 * 24 * 60 * 60)
        self.assertLessEqual(remaining.total_seconds(), 7 * 24 * 60 * 60)

    def test_starter_blocks_pro_features_with_402(self):
        self._plan("starter")
        for path in ("/api/workflows/", "/api/campaigns/", "/api/ai-followups/workbench", "/api/ai-chat/conversations"):
            response = self.client.get(path, headers=self.headers)
            self.assertEqual(response.status_code, 402, path)
            self.assertEqual(response.get_json()["code"], "upgrade_required", path)
        response = self.client.post("/api/workflows/", json={"name": "x"}, headers=self.headers)
        self.assertEqual(response.status_code, 402)
        self.assertEqual(response.get_json()["code"], "upgrade_required")
        response = self.client.post("/api/ai-chat/ask", json={"prompt": "hi"}, headers=self.headers)
        self.assertEqual(response.status_code, 402)
        response = self.client.post("/api/integrations/leads/1/call", headers=self.headers)
        self.assertEqual(response.status_code, 402)
        response = self.client.post("/api/integrations/inbound-webhook", headers=self.headers)
        self.assertEqual(response.status_code, 402)

    def test_pro_workflow_limit_is_ten(self):
        self._plan("pro")
        for i in range(10):
            db.session.add(WorkflowRule(tenant_id=7, name=f"r{i}", trigger_type="status_change", trigger_config="{}", actions="[]"))
        db.session.commit()
        with self.assertRaises(plan_service.PlanLimitError):
            plan_service.check(self.tenant, "limit", "workflows")

    def test_paid_extra_users_extend_only_the_user_limit(self):
        self._plan("starter")
        self.tenant.extra_user_count = 2
        current = plan_service.state(self.tenant)
        self.assertEqual(current["limits"]["users"], 3)
        self.assertEqual(current["limits"]["sources"], 1)

    @patch("services.razorpay_service.configured", return_value=True)
    def test_razorpay_configuration_revokes_testing_only_premium(self, _configured):
        self.tenant.plan_code = "premium"
        self.tenant.subscription_status = "testing"

        current = plan_service.state(self.tenant)

        self.assertEqual((current["plan_code"], current["status"]), ("premium", "trialing"))
        self.assertTrue(current["limits"]["ai_chat"])

    def test_user_limit(self):
        self._plan("starter")
        for i in range(1):
            db.session.add(User(name=f"u{i}", email=f"u{i}@example.com", role="employee", is_active=1, tenant_id=7, password_hash="x"))
        db.session.commit()
        with self.assertRaises(plan_service.PlanLimitError):
            plan_service.check(self.tenant, "limit", "users")

    def test_ended_trial_makes_the_workspace_read_only_except_billing(self):
        self._plan("pro", status="trialing", ends_in_days=-1)
        self.assertEqual(self.client.post("/api/leads/", json={"name": "x", "phone": "9000000000"}, headers=self.headers).status_code, 402)
        self.assertEqual(self.client.get("/api/billing/subscription", headers=self.headers).get_json()["status"], "expired")
        self.assertEqual(self.client.get("/api/billing/plans", headers=self.headers).status_code, 200)

    def test_subscription_endpoint_reports_limits_and_usage(self):
        self._plan("pro")
        record_usage(7, "whatsapp", "message", external_id="wamid.1")
        record_usage(7, "whatsapp", "message", external_id="wamid.1")
        record_usage(7, "ai", "lead_scoring")
        db.session.commit()
        data = self.client.get("/api/billing/subscription", headers=self.headers).get_json()
        self.assertEqual((data["plan_code"], data["limits"]["users"], data["usage"]["users"]), ("pro", 1, 1))
        self.assertFalse(data["online_payment"])  # billing settings absent in tests
        self.assertEqual(data["access_phase"], "full")
        self.assertEqual(data["provider_usage"]["services"]["whatsapp"]["units"], 1)
        self.assertEqual(data["provider_usage"]["services"]["ai"]["units"], 1)
        self.assertEqual(CrmUsageEvent.query.count(), 2)

    def _webhook(self, body):
        raw = json.dumps(body).encode()
        sig = hmac.new(b"whsecret", raw, hashlib.sha256).hexdigest()
        return self.client.post("/api/billing/webhook", data=raw, content_type="application/json",
                                headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": body["id"]})

    @patch.dict(os.environ, {"RAZORPAY_WEBHOOK_SECRET": "whsecret"})
    def test_paid_webhook_activates_the_plan_once(self):
        db.session.add(CrmSubscription(tenant_id=7, plan_code="premium", razorpay_subscription_id="sub_1", extra_user_count=3))
        db.session.commit()
        end = int((datetime.utcnow() + timedelta(days=30)).timestamp())
        body = {"id": "evt_1", "event": "subscription.charged",
                "payload": {"subscription": {"entity": {"id": "sub_1", "status": "active", "current_end": end}}, "payment": {"entity": {"id": "pay_recurring", "status": "captured", "currency": "INR", "amount": 1999600}}}}
        self.assertEqual(self._webhook(body).get_json()["status"], "processed")
        self.assertEqual(self._webhook(body).get_json()["status"], "duplicate")
        tenant = db.session.get(Tenant, 7)
        self.assertEqual((tenant.plan_code, tenant.subscription_status, tenant.extra_user_count), ("premium", "active", 3))

    @patch.dict(os.environ, {"RAZORPAY_WEBHOOK_SECRET": "whsecret"})
    @patch("services.razorpay_service.checkout_amount_paise", return_value=300)
    def test_payment_page_capture_activates_the_selected_plan_once(self, _amount):
        db.session.add(CrmPaymentPageIntent(
            tenant_id=7,
            user_id=self.admin.id,
            email="owner@example.com",
            plan_code="premium",
            extra_user_count=2,
        ))
        db.session.commit()
        body = {
            "id": "evt_page_1",
            "event": "payment.captured",
            "payload": {"payment": {"entity": {
                "id": "pay_page_1", "status": "captured", "amount": 300, "currency": "INR",
                "email": None,
                "notes": {
                    "crm_payment_intent_id": str(CrmPaymentPageIntent.query.one().id),
                    "tenant_id": "7", "plan_code": "premium",
                },
            }}},
        }

        self.assertEqual(self._webhook(body).get_json()["status"], "processed")
        self.assertEqual(self._webhook(body).get_json()["status"], "duplicate")
        tenant = db.session.get(Tenant, 7)
        intent = CrmPaymentPageIntent.query.one()
        subscription = CrmSubscription.query.one()
        self.assertEqual((tenant.plan_code, tenant.subscription_status, tenant.extra_user_count), ("premium", "active", 2))
        self.assertEqual((intent.status, intent.razorpay_payment_id, intent.amount_paise), ("paid", "pay_page_1", 300))
        self.assertEqual((subscription.plan_code, subscription.status), ("premium", "active"))

    @patch.dict(os.environ, {"RAZORPAY_WEBHOOK_SECRET": "whsecret"})
    @patch("services.razorpay_service.checkout_amount_paise", return_value=300)
    def test_payment_page_capture_rejects_an_amount_for_another_plan(self, _amount):
        self.tenant.plan_code = "starter"
        db.session.add(CrmPaymentPageIntent(
            tenant_id=7, user_id=self.admin.id, email="owner@example.com", plan_code="premium",
        ))
        db.session.commit()
        body = {
            "id": "evt_page_wrong_amount",
            "event": "payment.captured",
            "payload": {"payment": {"entity": {
                "id": "pay_wrong_amount", "status": "captured", "amount": 200,
                "currency": "INR", "email": "owner@example.com",
            }}},
        }

        self.assertEqual(self._webhook(body).get_json()["status"], "amount_mismatch")
        db.session.refresh(self.tenant)
        self.assertNotEqual(self.tenant.plan_code, "premium")
        self.assertEqual(CrmPaymentPageIntent.query.one().status, "pending")

    @patch.dict(os.environ, {"RAZORPAY_WEBHOOK_SECRET": "whsecret"})
    def test_webhook_with_bad_signature_is_rejected(self):
        response = self.client.post("/api/billing/webhook", data=b"{}", content_type="application/json",
                                    headers={"X-Razorpay-Signature": "bad"})
        self.assertEqual(response.status_code, 400)

if __name__ == "__main__":
    unittest.main()


class RecurringTaxTests(unittest.TestCase):
    def test_live_gst_amounts_and_seats(self):
        from services import razorpay_service as provider
        with patch.dict(os.environ, {"BILLING_RAZORPAY_KEY_ID":"rzp_live_mock", "BILLING_GST_INCLUSIVE":"true", "BILLING_LIVE_VALIDATION_ENABLED":"false"}):
            for base,total in [(79900,94282),(249900,294882),(499900,589882),(159800,188564)]:
                self.assertEqual(provider.checkout_amount_paise(base),total)
