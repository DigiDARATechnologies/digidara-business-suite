"""Monthly plans: channel gating, document limit, subscription webhook credits."""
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
from models import KnowledgeSource, Tenant
from rate_limit import auth_limiter, chat_limiter

WH_SECRET = "whsec_plans"


class MonthlyPlanTests(unittest.TestCase):
    def setUp(self):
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
        self.assertEqual([(p["code"], p["amount_paise"] // 100, p["tokens"]) for p in PLANS],
                         [("starter", 999, 1_000_000), ("pro", 2499, 4_000_000), ("premium", 5999, 12_000_000)])

    def test_starter_gets_website_and_whatsapp_but_not_instagram(self):
        self.assertEqual(self._agent("website").status_code, 201)
        self.assertEqual(self._agent("whatsapp").status_code, 201)
        response = self._agent("instagram")
        self.assertEqual(response.status_code, 402)
        self.assertIn("Pro", response.json()["detail"])

    def test_pro_unlocks_instagram_and_messenger(self):
        self._set_plan("pro")
        self.assertEqual(self._agent("instagram").status_code, 201)
        self.assertEqual(self._agent("messenger").status_code, 201)

    def test_document_limit_counts_new_names_only(self):
        agent_id = self._agent("website").json()["id"]
        with SessionLocal() as db:
            for i in range(20):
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
            "subscription": {"entity": {"id": "sub_1", "status": status, "current_end": int(time.time()) + 30 * 86400,
                                        "notes": {"product": "automation", "tenant_id": self.tenant_id, "plan_code": "pro"}}},
            "payment": {"entity": {"id": payment_id}},
        }}).encode()
        sig = hmac.new(WH_SECRET.encode(), body, hashlib.sha256).hexdigest()
        with mock.patch.dict(os.environ, {"RAZORPAY_WEBHOOK_SECRET": WH_SECRET}):
            return self.client.post("/api/billing/webhook", content=body, headers={"X-Razorpay-Signature": sig, "Content-Type": "application/json"})

    def test_each_paid_month_credits_the_plan_tokens_once(self):
        with SessionLocal() as db:
            before = db.get(Tenant, self.tenant_id).token_balance
        self._webhook("subscription.charged")
        self._webhook("subscription.charged")  # retried delivery
        with SessionLocal() as db:
            tenant = db.get(Tenant, self.tenant_id)
            self.assertEqual(tenant.token_balance - before, 4_000_000)
            self.assertEqual((tenant.plan, tenant.subscription_status), ("pro", "active"))
        self._webhook("subscription.charged", payment_id="pay_2")  # next month
        with SessionLocal() as db:
            self.assertEqual(db.get(Tenant, self.tenant_id).token_balance - before, 8_000_000)

    def test_billing_shows_plans_and_subscribing_needs_a_razorpay_plan(self):
        data = self.client.get("/api/billing", headers=self.headers).json()
        self.assertEqual([p["code"] for p in data["plans"]], ["starter", "pro", "premium"])
        with mock.patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_test_x", "RAZORPAY_KEY_SECRET": "s"}):
            response = self.client.post("/api/billing/subscribe", json={"plan_code": "pro"}, headers=self.headers)
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
