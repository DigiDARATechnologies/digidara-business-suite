import hashlib
import hmac
import json
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

import billing_service
from ai_client import ChatUsage
from fakes import completion
from billing_plans import PACKS, TRIAL_PLAN_TOKENS, TRIAL_TOKENS
from datetime import datetime, timedelta
from database import SessionLocal
from main import app
from models import Agent, Conversation, Tenant, TokenUsage
from rate_limit import auth_limiter, chat_limiter

KEY_ID, KEY_SECRET, WH_SECRET = "rzp_test_abc", "secret123", "whsec"


def _sig(secret: str, msg: bytes) -> str:
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


class BillingTests(unittest.TestCase):
    def setUp(self):
        # The email/WhatsApp notification queue uses MySQL-only SQL; tests run on SQLite.
        notifier = mock.patch("billing_notifications.safe_enqueue")
        notifier.start()
        self.addCleanup(notifier.stop)
        auth_limiter._buckets.clear()
        chat_limiter._buckets.clear()
        self.client = TestClient(app)
        self.env = mock.patch.dict(
            os.environ,
            {"RAZORPAY_KEY_ID": KEY_ID, "RAZORPAY_KEY_SECRET": KEY_SECRET, "RAZORPAY_WEBHOOK_SECRET": WH_SECRET,
             "BILLING_CHECKOUT_ENABLED": "true"},
        )
        self.env.start()
        self.token, self.tenant_id = self._signup()

    def tearDown(self):
        self.env.stop()

    def _signup(self):
        email = f"bill-{uuid.uuid4().hex}@example.com"
        res = self.client.post("/api/auth/signup", json={"business_name": "B", "email": email, "password": "Passw0rd!x"})
        self.assertEqual(res.status_code, 201)
        body = res.json()
        return body["access_token"], body["tenant_id"]

    def _h(self, token=None):
        return {"Authorization": f"Bearer {token or self.token}"}

    def _balance(self, tenant_id=None):
        db = SessionLocal()
        try:
            return db.scalar(select(Tenant.token_balance).where(Tenant.id == (tenant_id or self.tenant_id)))
        finally:
            db.close()

    def _order(self, pack="tokens_2m", token=None):
        order_id = f"order_{uuid.uuid4().hex[:14]}"
        fake = mock.Mock()
        fake.json.return_value = {"id": order_id}
        fake.raise_for_status.return_value = None
        with mock.patch("billing_service.httpx.post", return_value=fake) as post:
            res = self.client.post("/api/billing/orders", json={"pack_id": pack}, headers=self._h(token))
        return res, order_id, post

    # ---- balance / catalogue
    def test_new_tenant_gets_trial_credit_and_packs_are_listed(self):
        res = self.client.get("/api/billing", headers=self._h())
        self.assertEqual(res.status_code, 200)
        body = res.json()
        # a new signup is on the 14-day trial: TRIAL_PLAN_TOKENS plan tokens, no pack tokens
        self.assertEqual(body["balance_tokens"], TRIAL_PLAN_TOKENS)
        self.assertEqual(body["token_allowance"], TRIAL_PLAN_TOKENS)
        self.assertEqual(body["pack_tokens"], 0)
        self.assertIsNotNone(body["trial_ends_at"])
        self.assertTrue(body["razorpay_configured"])
        self.assertEqual([p["id"] for p in body["packs"]], [p["id"] for p in PACKS])

    def test_billing_requires_login(self):
        self.assertIn(self.client.get("/api/billing").status_code, (401, 403))

    # ---- orders
    def test_order_price_and_tokens_come_from_the_server_pack(self):
        res, order_id, post = self._order("tokens_10m")
        self.assertEqual(res.status_code, 200)
        sent = post.call_args.kwargs["json"]
        pack = next(p for p in PACKS if p["id"] == "tokens_10m")
        self.assertEqual(sent["amount"], pack["amount_paise"])
        self.assertEqual(sent["notes"]["tenant_id"], self.tenant_id)
        self.assertEqual(res.json()["order_id"], order_id)

    def test_unknown_pack_rejected(self):
        res, _, _ = self._order("free-lunch")
        self.assertEqual(res.status_code, 400)

    def test_orders_unavailable_without_keys(self):
        with mock.patch.dict(os.environ, {"RAZORPAY_KEY_ID": "", "RAZORPAY_KEY_SECRET": ""}):
            res = self.client.post("/api/billing/orders", json={"pack_id": "tokens_2m"}, headers=self._h())
        self.assertEqual(res.status_code, 503)

    # ---- verify
    def _verify(self, order_id, payment_id, signature, token=None):
        return self.client.post(
            "/api/billing/verify",
            json={"razorpay_order_id": order_id, "razorpay_payment_id": payment_id, "razorpay_signature": signature},
            headers=self._h(token),
        )

    def test_valid_payment_credits_once_and_is_idempotent(self):
        _, order_id, _ = self._order("tokens_2m")
        pay = f"pay_{uuid.uuid4().hex[:14]}"
        sig = _sig(KEY_SECRET, f"{order_id}|{pay}".encode())
        first = self._verify(order_id, pay, sig)
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.json()["credited"])
        expected = TRIAL_TOKENS + next(p for p in PACKS if p["id"] == "tokens_2m")["tokens"]
        self.assertEqual(self._balance(), expected)
        again = self._verify(order_id, pay, sig)
        self.assertFalse(again.json()["credited"])
        self.assertEqual(self._balance(), expected)

    def test_forged_signature_does_not_credit(self):
        _, order_id, _ = self._order()
        res = self._verify(order_id, "pay_x", "deadbeef")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self._balance(), TRIAL_TOKENS)

    def test_cannot_claim_another_tenants_order(self):
        _, order_id, _ = self._order()
        other_token, other_tenant = self._signup()
        pay = "pay_steal"
        sig = _sig(KEY_SECRET, f"{order_id}|{pay}".encode())
        res = self._verify(order_id, pay, sig, token=other_token)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self._balance(other_tenant), TRIAL_TOKENS)
        self.assertEqual(self._balance(), TRIAL_TOKENS)

    # ---- webhook
    def _webhook(self, payload, signature=None):
        raw = json.dumps(payload).encode()
        return self.client.post(
            "/api/billing/webhook",
            content=raw,
            headers={"X-Razorpay-Signature": signature if signature is not None else _sig(WH_SECRET, raw)},
        )

    def test_webhook_credits_and_does_not_double_credit_with_checkout(self):
        _, order_id, _ = self._order("tokens_2m")
        pay = f"pay_{uuid.uuid4().hex[:14]}"
        event = {"event": "payment.captured", "payload": {"payment": {"entity": {"id": pay, "order_id": order_id}}}}
        self.assertEqual(self._webhook(event).status_code, 200)
        expected = TRIAL_TOKENS + 2_000_000  # pack tokens
        self.assertEqual(self._balance(), expected)
        self._webhook(event)
        self._verify(order_id, pay, _sig(KEY_SECRET, f"{order_id}|{pay}".encode()))
        self.assertEqual(self._balance(), expected)

    def test_webhook_bad_signature_rejected(self):
        _, order_id, _ = self._order()
        event = {"event": "payment.captured", "payload": {"payment": {"entity": {"id": "p", "order_id": order_id}}}}
        self.assertEqual(self._webhook(event, signature="nope").status_code, 400)
        self.assertEqual(self._balance(), TRIAL_TOKENS)

    def test_webhook_unknown_order_is_acknowledged(self):
        event = {"event": "payment.captured", "payload": {"payment": {"entity": {"id": "p", "order_id": "order_unknown"}}}}
        self.assertEqual(self._webhook(event).status_code, 200)

    # ---- metering & enforcement
    def _agent(self):
        db = SessionLocal()
        try:
            a = Agent(tenant_id=self.tenant_id, name="Bot", channel="website", tone="friendly")
            db.add(a)
            db.commit()
            return a.id
        finally:
            db.close()

    def _set_balance(self, value):
        db = SessionLocal()
        try:
            db.get(Tenant, self.tenant_id).token_balance = value
            db.commit()
        finally:
            db.close()

    def _chat(self, agent_id):
        with mock.patch("ai_engine.llm_complete", return_value=completion("hi", tokens=(400, 100))) as gen:
            res = self.client.post(
                "/api/chat",
                json={"agent_id": agent_id, "visitor_id": "dash-test", "message": "hello"},
                headers=self._h(),
            )
        return res, gen

    def _end_trial(self):
        db = SessionLocal()
        try:
            db.get(Tenant, self.tenant_id).trial_ends_at = datetime.utcnow() - timedelta(days=1)
            db.commit()
        finally:
            db.close()

    def test_a_reply_uses_plan_tokens_first(self):
        agent_id = self._agent()
        res, _ = self._chat(agent_id)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self._balance(), 0)  # trial tokens are used first; pack tokens untouched
        db = SessionLocal()
        try:
            self.assertEqual(billing_service.tokens_used(db, self.tenant_id), 500)
            self.assertEqual(billing_service.replies_used(db, self.tenant_id), 1)
            rows = db.scalars(select(TokenUsage).where(TokenUsage.agent_id == agent_id)).all()
            self.assertEqual(sum(r.input_tokens + r.output_tokens for r in rows), 500)
        finally:
            db.close()

    def test_pack_tokens_are_spent_once_plan_tokens_run_out(self):
        agent_id = self._agent()
        self._end_trial()
        self._set_balance(5_000)
        res, _ = self._chat(agent_id)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self._balance(), 4_500)

    def test_no_ai_call_and_402_for_owner_when_out_of_tokens(self):
        agent_id = self._agent()
        self._end_trial()
        self._set_balance(0)
        res, gen = self._chat(agent_id)
        self.assertEqual(res.status_code, 402)
        gen.assert_not_called()

    def test_record_usage_notifies_owner_once_when_tokens_run_out(self):
        agent_id = self._agent()
        self._end_trial()
        self._set_balance(700)
        db = SessionLocal()
        try:
            conv = Conversation(tenant_id=self.tenant_id, agent_id=agent_id, channel="test", visitor_id="v")
            db.add(conv)
            db.flush()
            with mock.patch("billing_service.send_email") as send:
                for _ in range(3):
                    billing_service.record_usage(
                        db, tenant_id=self.tenant_id, agent_id=agent_id, conversation_id=conv.id, usage=ChatUsage(250, 100)
                    )
                    db.flush()
            db.commit()
            self.assertEqual(send.call_count, 1)
            self.assertEqual(db.scalar(select(Tenant.token_balance).where(Tenant.id == self.tenant_id)), -350)
        finally:
            db.close()

    def test_background_ai_work_is_not_a_reply(self):
        agent_id = self._agent()
        db = SessionLocal()
        try:
            conv = Conversation(tenant_id=self.tenant_id, agent_id=agent_id, channel="test", visitor_id="v")
            db.add(conv)
            db.flush()
            billing_service.record_usage(db, tenant_id=self.tenant_id, agent_id=agent_id, conversation_id=conv.id,
                                         usage=ChatUsage(100, 10), reply=False)
            db.commit()
            self.assertEqual(billing_service.replies_used(db, self.tenant_id), 0)
        finally:
            db.close()

    # ---- overview
    def test_overview_reports_per_agent_tokens_and_tenant_isolation(self):
        agent_id = self._agent()
        self._chat(agent_id)
        res = self.client.get("/api/dashboard/overview?days=7", headers=self._h())
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["tokens_used"], 500)
        self.assertEqual(len(body["series"]), 7)
        mine = next(a for a in body["agents"] if a["agent_id"] == agent_id)
        self.assertEqual((mine["input_tokens"], mine["output_tokens"]), (400, 100))
        self.assertEqual(body["balance_tokens"], TRIAL_PLAN_TOKENS - 500)
        self.assertEqual(body["ai_replies"], 1)

        other_token, _ = self._signup()
        other = self.client.get("/api/dashboard/overview?days=7", headers=self._h(other_token)).json()
        self.assertEqual(other["tokens_used"], 0)
        self.assertEqual(other["agents"], [])


if __name__ == "__main__":
    unittest.main()
