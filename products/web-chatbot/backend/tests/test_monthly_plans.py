"""Monthly plans: AI tokens, channel slots (+ paid extra channels), documents, subscription webhook."""
import hashlib
import hmac
import json
import os
import time
import unittest
import uuid
from unittest import mock

from fastapi.testclient import TestClient

from billing_plans import PLANS
from database import SessionLocal
from main import app
from models import KnowledgeSource, Tenant, RazorpayPlan
from rate_limit import auth_limiter, chat_limiter

WH_SECRET = "whsec_plans"


class MonthlyPlanTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        notifier = patch("billing_notifications.safe_enqueue")
        notifier.start()
        self.addCleanup(notifier.stop)
        cancellation = patch("billing_whatsapp.record_cancellation")
        cancellation.start()
        self.addCleanup(cancellation.stop)
        auth_limiter._buckets.clear()
        chat_limiter._buckets.clear()
        self.client = TestClient(app)
        res = self.client.post("/api/auth/signup", json={
            "business_name": "Plan Shop", "email": f"plan-{uuid.uuid4().hex}@example.com", "password": "Passw0rd!x"})
        self.headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
        self.tenant_id = self.client.get("/api/auth/tenant", headers=self.headers).json()["id"]

    def _set_plan(self, code):
        with SessionLocal() as db:
            tenant = db.get(Tenant, self.tenant_id)
            tenant.plan, tenant.subscription_status = code, "active"
            db.commit()

    def _agent(self, channel):
        return self.client.post("/api/agents", json={"name": f"{channel} bot", "channel": channel, "tone": "x"}, headers=self.headers)

    def test_catalogue_matches_the_approved_prices(self):
        self.assertEqual(
            [(p["code"], p["amount_paise"] // 100, p["tokens"], p["social_channels"], p["documents"]) for p in PLANS],
            [("starter", 499, 3_000_000, 1, 5), ("pro", 1499, 12_000_000, 2, 10), ("social", 1999, 20_000_000, 3, 25), ("flex", 1999, 20_000_000, 3, 25), ("premium", 2999, 40_000_000, 4, None)],
        )

    def _slots(self, extra):
        with SessionLocal() as db:
            db.get(Tenant, self.tenant_id).extra_channel_slots = extra
            db.commit()

    def test_starter_gets_website_plus_one_channel_of_choice(self):
        self._set_plan("starter")
        self.assertEqual(self._agent("website").status_code, 201)
        self.assertEqual(self._agent("instagram").status_code, 402)  # website occupies the one slot
        response = self._agent("whatsapp")
        self.assertEqual(response.status_code, 402)
        self.assertIn("extra channel", response.json()["detail"])

    def test_a_paid_extra_channel_avoids_upgrading(self):
        self._set_plan("starter")
        self._slots(1)
        self.assertEqual(self._agent("instagram").status_code, 201)
        self.assertEqual(self._agent("messenger").status_code, 201)
        self.assertEqual(self._agent("whatsapp").status_code, 402)

    def test_trial_and_pro_get_two_channels_premium_all_three(self):
        # a new signup is on the 14-day trial, which has Pro limits
        self.assertEqual(self._agent("whatsapp").status_code, 201)
        self.assertEqual(self._agent("instagram").status_code, 201)
        self.assertEqual(self._agent("messenger").status_code, 402)
        self._set_plan("premium")
        self.assertEqual(self._agent("messenger").status_code, 201)

    def test_legacy_workspace_is_unlimited(self):
        with SessionLocal() as db:
            tenant = db.get(Tenant, self.tenant_id)
            tenant.plan, tenant.subscription_status = "legacy", "none"
            db.commit()
        for channel in ("whatsapp", "instagram", "messenger"):
            self.assertEqual(self._agent(channel).status_code, 201)

    def test_document_limit_counts_new_names_only(self):
        self._set_plan("starter")
        agent_id = self._agent("website").json()["id"]
        with SessionLocal() as db:
            for i in range(5):
                db.add(KnowledgeSource(tenant_id=self.tenant_id, agent_id=agent_id, source_name=f"doc{i}", text="x"))
            db.commit()
        import plan_service
        from fastapi import HTTPException
        with SessionLocal() as db:
            with self.assertRaises(HTTPException):
                plan_service.check_document(db, self.tenant_id, agent_id, "new doc")
            plan_service.check_document(db, self.tenant_id, agent_id, "doc3")  # replacing is fine

    def _webhook(self, event_name, payment_id="pay_1", status="active"):
        body = json.dumps({"event": event_name, "payload": {
            "subscription": {"entity": {"id": "sub_1", "plan_id": "plan_pro", "status": status, "current_end": int(time.time()) + 30 * 86400,
                                        "notes": {"product": "automation", "tenant_id": self.tenant_id, "plan_code": "pro"}}},
            "payment": {"entity": {"id": payment_id, "status": "captured", "currency": "INR", "amount": 149900}},
        }}).encode()
        sig = hmac.new(WH_SECRET.encode(), body, hashlib.sha256).hexdigest()
        with mock.patch.dict(os.environ, {"RAZORPAY_WEBHOOK_SECRET": WH_SECRET}):
            return self.client.post("/api/billing/webhook", content=body, headers={"X-Razorpay-Signature": sig, "Content-Type": "application/json"})

    def test_each_paid_month_activates_the_plan_tokens_once(self):
        import billing_service
        with SessionLocal() as db:
            before = db.get(Tenant, self.tenant_id).token_balance
        with SessionLocal() as db:
            db.get(Tenant, self.tenant_id).razorpay_subscription_id = "sub_1"
            db.merge(RazorpayPlan(code="pro", amount_paise=149900, razorpay_plan_id="plan_pro"))
            db.commit()
        self._webhook("subscription.charged")
        self._webhook("subscription.charged")  # retried delivery
        with SessionLocal() as db:
            tenant = db.get(Tenant, self.tenant_id)
            self.assertEqual((tenant.plan, tenant.subscription_status), ("pro", "active"))
            # plan tokens are a monthly allowance, not added to the pack-token balance
            self.assertEqual(tenant.token_balance, before)
            self.assertEqual(billing_service.token_allowance(tenant), 12_000_000)
        data = self.client.get("/api/billing", headers=self.headers).json()
        self.assertEqual(data["token_allowance"], 12_000_000)
        self.assertEqual(data["channel_slots"], 2)

    def test_authorisation_alone_does_not_grant_paid_access(self):
        with SessionLocal() as db:
            db.get(Tenant, self.tenant_id).razorpay_subscription_id = "sub_1"
            db.commit()
        self._webhook("subscription.authenticated", status="authenticated")
        self._webhook("subscription.activated")
        with SessionLocal() as db:
            tenant = db.get(Tenant, self.tenant_id)
            self.assertNotEqual(tenant.subscription_status, "active")
            self.assertEqual(tenant.plan, "free")

    def test_unmatched_subscription_does_not_activate(self):
        self._webhook("subscription.charged")
        with SessionLocal() as db:
            self.assertNotEqual(db.get(Tenant, self.tenant_id).subscription_status, "active")

    def test_billing_shows_plans_and_subscribing_needs_a_razorpay_plan(self):
        data = self.client.get("/api/billing", headers=self.headers).json()
        self.assertEqual([p["code"] for p in data["plans"]], ["starter", "pro", "social", "flex", "premium"])
        with mock.patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_test_x", "RAZORPAY_KEY_SECRET": "s"}):
            response = self.client.post("/api/billing/subscribe", json={"plan_code": "pro", "channels": ["website", "whatsapp"]}, headers=self.headers)
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
