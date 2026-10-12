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
from models import Tenant, User, WorkflowRule
from models.billing import CrmSubscription
from services import plan_service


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
        table = {p["code"]: (p["price_paise"] // 100, p["users"]) for p in plan_service.PLAN_CATALOG}
        self.assertEqual(table, {"starter": (1499, 3), "pro": (3999, 10), "premium": (8999, 25)})

    def test_every_rule_points_at_a_real_route(self):
        endpoints = {rule.endpoint for rule in self.app.url_map.iter_rules()}
        self.assertEqual(set(plan_service.ENDPOINT_RULES) - endpoints, set())

    def test_existing_workspaces_are_legacy_and_unlimited(self):
        current = plan_service.state(self.tenant)
        self.assertEqual(current["status"], "legacy")
        self.assertIsNone(current["limits"]["users"])
        self.assertTrue(current["limits"]["ai_chat"])

    def test_new_workspace_gets_a_14_day_pro_trial(self):
        tenant = Tenant(name="New", slug="new", status="active")
        plan_service.start_trial(tenant)
        current = plan_service.state(tenant)
        self.assertEqual((current["status"], current["limits"]["users"], current["limits"]["campaigns"]), ("trialing", 10, True))
        self.assertAlmostEqual((tenant.current_period_end - datetime.utcnow()).days, 13, delta=1)

    def test_starter_blocks_pro_features_with_402(self):
        self._plan("starter")
        response = self.client.post("/api/workflows/", json={"name": "x"}, headers=self.headers)
        self.assertEqual(response.status_code, 402)
        self.assertEqual(response.get_json()["code"], "upgrade_required")
        response = self.client.post("/api/ai-chat/ask", json={"prompt": "hi"}, headers=self.headers)
        self.assertEqual(response.status_code, 402)

    def test_pro_workflow_limit_is_ten(self):
        self._plan("pro")
        for i in range(10):
            db.session.add(WorkflowRule(tenant_id=7, name=f"r{i}", trigger_type="status_change", trigger_config="{}", actions="[]"))
        db.session.commit()
        with self.assertRaises(plan_service.PlanLimitError):
            plan_service.check(self.tenant, "limit", "workflows")

    def test_user_limit(self):
        self._plan("starter")
        for i in range(2):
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
        data = self.client.get("/api/billing/subscription", headers=self.headers).get_json()
        self.assertEqual((data["plan_code"], data["limits"]["users"], data["usage"]["users"]), ("pro", 10, 1))

    def _webhook(self, body):
        raw = json.dumps(body).encode()
        sig = hmac.new(b"whsecret", raw, hashlib.sha256).hexdigest()
        return self.client.post("/api/billing/webhook", data=raw, content_type="application/json",
                                headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": body["id"]})

    @patch.dict(os.environ, {"RAZORPAY_WEBHOOK_SECRET": "whsecret"})
    def test_paid_webhook_activates_the_plan_once(self):
        db.session.add(CrmSubscription(tenant_id=7, plan_code="premium", razorpay_subscription_id="sub_1"))
        db.session.commit()
        end = int((datetime.utcnow() + timedelta(days=30)).timestamp())
        body = {"id": "evt_1", "event": "subscription.activated",
                "payload": {"subscription": {"entity": {"id": "sub_1", "status": "active", "current_end": end}}}}
        self.assertEqual(self._webhook(body).get_json()["status"], "processed")
        self.assertEqual(self._webhook(body).get_json()["status"], "duplicate")
        tenant = db.session.get(Tenant, 7)
        self.assertEqual((tenant.plan_code, tenant.subscription_status), ("premium", "active"))

    @patch.dict(os.environ, {"RAZORPAY_WEBHOOK_SECRET": "whsecret"})
    def test_webhook_with_bad_signature_is_rejected(self):
        response = self.client.post("/api/billing/webhook", data=b"{}", content_type="application/json",
                                    headers={"X-Razorpay-Signature": "bad"})
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
