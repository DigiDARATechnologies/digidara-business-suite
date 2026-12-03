"""Razorpay monthly autopay: pricing, signatures, webhook, access phases,
change flow and legacy protection. Razorpay is always mocked; any real HTTP
call fails the test."""
import hashlib
import hmac
import json
import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-autopay-secret-key-over-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-autopay-jwt-key-over-32-bytes!!"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Tenant, User
from models.billing import CrmBillingPayment, CrmPaymentEvent, CrmSubscription
from services import autopay_service, billing_access, billing_config, plan_service, razorpay_service

KEY_SECRET = "rzp_secret_for_tests"
WEBHOOK_SECRET = "crm_webhook_secret_for_tests"
ENV = {
    "RZP_KEY_ID": "rzp_test_autopay",
    "RZP_KEY_SECRET": KEY_SECRET,
    "RZP_CRM_WEBHOOK_SECRET": WEBHOOK_SECRET,
    "RZP_CRM_PLAN_STARTER_M": "plan_starter_m",
    "RZP_CRM_PLAN_GROWTH_M": "plan_growth_m",
    "RZP_CRM_PLAN_PRO_M": "plan_pro_m",
    "RZP_CRM_PLAN_BUSINESS_M": "plan_business_m",
}


def _no_network(*_args, **_kwargs):
    raise AssertionError("Tests must never call Razorpay")


class PricingTests(unittest.TestCase):
    def test_amounts_include_18_percent_gst_in_integer_paise(self):
        expected = {"starter": 117_882, "growth": 353_882, "pro": 825_882, "business": 1_769_882}
        self.assertEqual({plan: billing_config.total_paise(plan) for plan in billing_config.PLAN_ORDER}, expected)
        self.assertEqual(billing_config.price_card("business")["total_display"], "₹17,698.82")
        self.assertEqual(billing_config.price_card("growth")["base_display"], "₹2,999")
        self.assertTrue(billing_config.price_card("business")["high_value_mandate"])
        self.assertFalse(billing_config.price_card("pro")["high_value_mandate"])

    def test_plan_ids_come_only_from_env_with_a_cycle(self):
        with patch.dict(os.environ, ENV):
            self.assertEqual(billing_config.plan_id("pro"), "plan_pro_m")
            self.assertEqual(billing_config.plan_for_razorpay_id("plan_growth_m"), ("growth", "monthly"))
            self.assertIsNone(billing_config.plan_for_razorpay_id("plan_TynyXfHvl6KA6d"))
            self.assertTrue(billing_config.configured())
        with patch.dict(os.environ, {**ENV, "RZP_CRM_PLAN_PRO_M": ""}):
            self.assertIn("RZP_CRM_PLAN_PRO_M", billing_config.missing_settings())

    def test_key_lookup_order(self):
        with patch.dict(os.environ, {"RZP_KEY_ID": "", "BILLING_RAZORPAY_KEY_ID": "rzp_b", "RAZORPAY_KEY_ID": "rzp_c"}):
            self.assertEqual(billing_config.key_id(), "rzp_b")
        with patch.dict(os.environ, {"RZP_KEY_ID": "rzp_a", "BILLING_RAZORPAY_KEY_ID": "rzp_b"}):
            self.assertEqual(billing_config.key_id(), "rzp_a")
        with patch.dict(os.environ, {"RZP_CRM_WEBHOOK_SECRET": "", "RAZORPAY_WEBHOOK_SECRET": "old"}):
            self.assertEqual(billing_config.webhook_secret(), "old")

    def test_no_plan_creation_code_remains(self):
        self.assertFalse(hasattr(razorpay_service, "create_plan"))


class SignatureTests(unittest.TestCase):
    def test_payment_signature_valid_and_tampered(self):
        with patch.dict(os.environ, ENV):
            good = hmac.new(KEY_SECRET.encode(), b"pay_1|sub_1", hashlib.sha256).hexdigest()
            self.assertTrue(razorpay_service.verify_subscription_payment("pay_1", "sub_1", good))
            self.assertFalse(razorpay_service.verify_subscription_payment("pay_2", "sub_1", good))
            self.assertFalse(razorpay_service.verify_subscription_payment("pay_1", "sub_1", good[:-1] + "0"))

    def test_webhook_signature_valid_and_tampered(self):
        with patch.dict(os.environ, ENV):
            raw = b'{"event":"x"}'
            good = hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
            self.assertTrue(razorpay_service.verify_webhook(raw, good))
            self.assertFalse(razorpay_service.verify_webhook(raw + b" ", good))


class AutopayTestCase(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, ENV)
        self.env.start()
        self.network = patch("requests.request", side_effect=_no_network)
        self.network.start()
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        self.tenant = Tenant(id=7, name="Acme", slug="acme", status="active")
        plan_service.start_trial(self.tenant)
        db.session.add(self.tenant)
        db.session.add(Tenant(id=8, name="Other", slug="other", status="active"))
        db.session.flush()
        self.admin = User(name="Owner", email="owner@example.com", phone="9000000000", role="admin", is_active=1, tenant_id=7)
        self.admin.set_password("Password@123")
        self.employee = User(name="Staff", email="staff@example.com", role="employee", is_active=1, tenant_id=7)
        self.employee.set_password("Password@123")
        db.session.add_all([self.admin, self.employee])
        db.session.commit()
        self.client = self.app.test_client()
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}
        self.employee_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.employee.id))}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()
        self.network.stop()
        self.env.stop()

    # ---------------------------------------------------------------- helpers
    def _row(self, sub_id="sub_1", plan="growth", status="active", method="card", days_left=20, **extra):
        values = dict(tenant_id=7, plan_code=plan, cycle="monthly", razorpay_plan_id=billing_config.plan_id(plan),
                      razorpay_subscription_id=sub_id, status=status, payment_method=method,
                      amount_paise=billing_config.total_paise(plan), extra_user_count=0,
                      current_start=datetime.utcnow() - timedelta(days=10),
                      current_period_end=datetime.utcnow() + timedelta(days=days_left))
        values.update(extra)
        row = CrmSubscription(**values)
        db.session.add(row)
        db.session.commit()
        return row

    def _paid(self, plan="growth", **row_kwargs):
        row = self._row(plan=plan, **row_kwargs)
        autopay_service.sync_tenant(self.tenant)
        db.session.commit()
        return row

    def _legacy_row(self, sub_id="sub_legacy", status="active"):
        self.tenant.entitlement_version = "legacy_v1"
        self.tenant.plan_code = "pro"
        self.tenant.subscription_status = "active"
        self.tenant.current_period_end = datetime.utcnow() + timedelta(days=15)
        row = CrmSubscription(tenant_id=7, plan_code="pro", razorpay_subscription_id=sub_id, status=status,
                              current_period_end=self.tenant.current_period_end, extra_user_count=0)
        db.session.add(row)
        db.session.commit()
        return row

    def _event(self, event_id, name, sub=None, payment=None, invoice=None, path="/api/razorpay/webhook", secret=WEBHOOK_SECRET):
        payload = {}
        if sub is not None:
            payload["subscription"] = {"entity": sub}
        if payment is not None:
            payload["payment"] = {"entity": payment}
        if invoice is not None:
            payload["invoice"] = {"entity": invoice}
        raw = json.dumps({"event": name, "payload": payload}).encode()
        signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        return self.client.post(path, data=raw, content_type="application/json",
                                headers={"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": event_id})

    @staticmethod
    def _entity(sub_id, status, plan_id="plan_growth_m", days_left=30, method="upi", notes=None, start=None):
        now = datetime.utcnow()
        return {"id": sub_id, "status": status, "plan_id": plan_id, "payment_method": method,
                "current_start": int((start or now).timestamp()),
                "current_end": int((now + timedelta(days=days_left)).timestamp()),
                "notes": notes if notes is not None else {"app": "crm", "workspace_id": "7"}}


class SubscribeTests(AutopayTestCase):
    @patch("services.razorpay_service.create_subscription", return_value={"id": "sub_new", "status": "created"})
    def test_trial_subscribe_authorises_now_and_charges_at_trial_end(self, create):
        response = self.client.post("/api/billing/subscribe", headers=self.headers,
                                    json={"plan": "pro", "amount": 1, "plan_id": "plan_evil", "quantity": 9})
        self.assertEqual(response.status_code, 200, response.get_json())
        data = response.get_json()
        self.assertEqual((data["subscription_id"], data["key_id"], data["plan"]), ("sub_new", "rzp_test_autopay", "pro"))
        self.assertEqual(data["amount_display"], "₹8,258.82/month")
        self.assertEqual(data["prefill"]["email"], "owner@example.com")
        args, kwargs = create.call_args
        self.assertEqual(args[0], "plan_pro_m")  # never the client's plan_id
        self.assertEqual(kwargs["total_count"], 36)
        self.assertEqual(kwargs["start_at"], self.tenant.trial_ends_at)
        self.assertEqual({k: kwargs["notes"][k] for k in ("workspace_id", "plan", "cycle", "app")},
                         {"workspace_id": "7", "plan": "pro", "cycle": "monthly", "app": "crm"})
        row = CrmSubscription.query.one()
        self.assertEqual((row.amount_paise, row.is_legacy, row.razorpay_plan_id), (825_882, False, "plan_pro_m"))
        self.assertNotIn("secret", json.dumps(data).lower())

    @patch("services.razorpay_service.create_subscription", return_value={"id": "sub_new", "status": "created"})
    def test_duplicate_click_reuses_the_recent_created_subscription(self, create):
        first = self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "growth"}).get_json()
        second = self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "growth"}).get_json()
        self.assertEqual(first["subscription_id"], second["subscription_id"])
        self.assertEqual(create.call_count, 1)

    def test_billing_actions_are_admin_only(self):
        for method, path in (("get", "/api/billing/status"), ("post", "/api/billing/subscribe"),
                             ("post", "/api/billing/cancel"), ("post", "/api/billing/verify")):
            response = getattr(self.client, method)(path, headers=self.employee_headers, json={})
            self.assertEqual(response.status_code, 403, path)

    def test_missing_configuration_disables_only_billing_actions(self):
        with patch.dict(os.environ, {"RZP_CRM_PLAN_BUSINESS_M": ""}):
            response = self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "growth"})
            self.assertEqual((response.status_code, response.get_json()["code"]), (503, "BILLING_NOT_CONFIGURED"))
            status = self.client.get("/api/billing/status", headers=self.headers).get_json()
            self.assertEqual((status["configured"], status["message"]), (False, "Billing temporarily unavailable"))
            self.assertEqual(self.client.get("/api/billing/subscription", headers=self.headers).status_code, 200)

    def test_unknown_plan_is_rejected(self):
        response = self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "platinum"})
        self.assertEqual(response.status_code, 400)


class VerifyTests(AutopayTestCase):
    def _signature(self, payment_id, sub_id):
        return hmac.new(KEY_SECRET.encode(), f"{payment_id}|{sub_id}".encode(), hashlib.sha256).hexdigest()

    @patch("services.razorpay_service.fetch_subscription")
    def test_verify_marks_authenticated_and_saves_payment_method(self, fetch):
        self._row(sub_id="sub_v", plan="pro", status="created", method=None)
        fetch.return_value = self._entity("sub_v", "authenticated", plan_id="plan_pro_m", method="upi")
        response = self.client.post("/api/billing/verify", headers=self.headers, json={
            "razorpay_payment_id": "pay_1", "razorpay_subscription_id": "sub_v",
            "razorpay_signature": self._signature("pay_1", "sub_v")})
        self.assertEqual(response.status_code, 200, response.get_json())
        row = CrmSubscription.query.filter_by(razorpay_subscription_id="sub_v").one()
        self.assertEqual((row.status, row.payment_method), ("authenticated", "upi"))
        tenant = db.session.get(Tenant, 7)
        # Trial features stay until the trial ends.
        self.assertEqual((tenant.subscription_status, tenant.plan_code), ("authenticated", "growth"))

    def test_tampered_signature_is_rejected(self):
        self._row(sub_id="sub_v", status="created")
        response = self.client.post("/api/billing/verify", headers=self.headers, json={
            "razorpay_payment_id": "pay_1", "razorpay_subscription_id": "sub_v", "razorpay_signature": "0" * 64})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(CrmSubscription.query.one().status, "created")

    def test_another_workspaces_subscription_cannot_be_verified(self):
        db.session.add(CrmSubscription(tenant_id=8, plan_code="growth", razorpay_plan_id="plan_growth_m",
                                       razorpay_subscription_id="sub_other", status="created"))
        db.session.commit()
        response = self.client.post("/api/billing/verify", headers=self.headers, json={
            "razorpay_payment_id": "pay_1", "razorpay_subscription_id": "sub_other",
            "razorpay_signature": self._signature("pay_1", "sub_other")})
        self.assertEqual(response.status_code, 404)


class WebhookTests(AutopayTestCase):
    def test_invalid_signature_is_400_on_both_paths(self):
        for path in ("/api/razorpay/webhook", "/api/billing/webhook"):
            response = self._event("evt_bad", "subscription.activated", self._entity("sub_1", "active"),
                                   path=path, secret="wrong")
            self.assertEqual(response.status_code, 400)

    def test_old_secret_name_still_verifies_the_old_path(self):
        with patch.dict(os.environ, {"RZP_CRM_WEBHOOK_SECRET": "", "RAZORPAY_WEBHOOK_SECRET": "legacy_secret"}):
            self._row(sub_id="sub_1", status="authenticated")
            response = self._event("evt_old", "subscription.activated", self._entity("sub_1", "active"),
                                   path="/api/billing/webhook", secret="legacy_secret")
            self.assertEqual(response.get_json()["status"], "processed")

    def test_activation_applies_plan_and_ends_trial(self):
        self._row(sub_id="sub_1", plan="pro", status="authenticated")
        response = self._event("evt_1", "subscription.activated", self._entity("sub_1", "active", plan_id="plan_pro_m"))
        self.assertEqual(response.get_json()["status"], "processed")
        tenant = db.session.get(Tenant, 7)
        self.assertEqual((tenant.subscription_status, tenant.plan_code, tenant.entitlement_version),
                         ("active", "pro", "catalog_v2"))

    def test_charged_records_one_payment_and_duplicates_are_ignored(self):
        self._row(sub_id="sub_1", status="authenticated")
        payment = {"id": "pay_1", "status": "captured", "amount": 353_882, "currency": "INR", "invoice_id": "inv_1"}
        first = self._event("evt_c1", "subscription.charged", self._entity("sub_1", "active"), payment=payment)
        again = self._event("evt_c1", "subscription.charged", self._entity("sub_1", "active"), payment=payment)
        retry = self._event("evt_c2", "subscription.charged", self._entity("sub_1", "active"), payment=payment)
        self.assertEqual([r.get_json()["status"] for r in (first, again, retry)], ["processed", "duplicate", "processed"])
        self.assertEqual(CrmBillingPayment.query.count(), 1)
        self.assertEqual(CrmBillingPayment.query.one().amount_paise, 353_882)
        self._event("evt_inv", "invoice.paid", invoice={"id": "inv_1", "subscription_id": "sub_1",
                                                          "payment_id": "pay_1", "short_url": "https://rzp.io/i/x"})
        self.assertEqual(CrmBillingPayment.query.one().invoice_url, "https://rzp.io/i/x")
        self.assertIsNone(db.session.get(Tenant, 7).billing_issue_since)

    def test_other_apps_events_are_ignored_and_not_stored(self):
        response = self._event("evt_tely", "subscription.charged",
                               self._entity("sub_tely", "active", notes={"app": "tely"}),
                               payment={"id": "pay_tely", "status": "captured", "amount": 100})
        self.assertEqual((response.status_code, response.get_json()["status"]), (200, "ignored"))
        self.assertIsNone(CrmPaymentEvent.query.filter_by(event_id="evt_tely").one().payload)
        self.assertEqual(CrmBillingPayment.query.count(), 0)

    def test_old_notes_format_is_accepted(self):
        response = self._event("evt_adopt", "subscription.authenticated",
                               self._entity("sub_lost", "authenticated", notes={"product": "crm", "tenant_id": "7"}))
        self.assertEqual(response.get_json()["status"], "processed")
        self.assertEqual(CrmSubscription.query.filter_by(razorpay_subscription_id="sub_lost").one().tenant_id, 7)

    def test_pending_sets_failure_and_charge_clears_it(self):
        self._paid(sub_id="sub_1")
        self._event("evt_p", "subscription.pending", self._entity("sub_1", "pending"))
        tenant = db.session.get(Tenant, 7)
        self.assertEqual(tenant.subscription_status, "past_due")
        self.assertIsNotNone(tenant.billing_issue_since)
        status = self.client.get("/api/billing/status", headers=self.headers).get_json()
        self.assertEqual(status["banner"]["kind"], "payment_failed")
        self._event("evt_ok", "subscription.charged", self._entity("sub_1", "active"),
                    payment={"id": "pay_2", "status": "captured", "amount": 353_882})
        self.assertIsNone(db.session.get(Tenant, 7).billing_issue_since)

    def test_cancelled_keeps_access_until_current_end_then_read_only(self):
        self._paid(sub_id="sub_1")
        self._event("evt_x", "subscription.cancelled", self._entity("sub_1", "cancelled", days_left=5))
        tenant = db.session.get(Tenant, 7)
        self.assertEqual(tenant.subscription_status, "cancelled")
        self.assertEqual(billing_access.evaluate(tenant)["phase"], "full")
        later = datetime.utcnow() + timedelta(days=6)
        self.assertEqual(billing_access.evaluate(tenant, later)["phase"], "read_only")

    def test_failed_processing_is_retried(self):
        self._row(sub_id="sub_1", status="authenticated")
        with patch("services.autopay_service.handle_event", side_effect=RuntimeError("boom")):
            self.assertEqual(self._event("evt_r", "subscription.activated", self._entity("sub_1", "active")).status_code, 500)
        self.assertEqual(self._event("evt_r", "subscription.activated", self._entity("sub_1", "active")).get_json()["status"], "processed")


class AccessPhaseTests(AutopayTestCase):
    def _lead(self, headers):
        return self.client.post("/api/leads/", json={"name": "Lead", "phone": "9000000001"}, headers=headers)

    def test_trial_and_active_have_full_access(self):
        self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "full")
        self._paid()
        self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "full")

    def test_payment_failure_grace_then_read_only_then_lock(self):
        self._paid(status="halted")
        now = datetime.utcnow()
        self.tenant.billing_issue_since = now - timedelta(days=2)
        self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "grace")
        self.tenant.billing_issue_since = now - timedelta(days=4)
        with patch.dict(os.environ, {"BILLING_LOCK_START": (now - timedelta(days=30)).date().isoformat()}):
            self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "read_only")
            self.tenant.billing_issue_since = now - timedelta(days=11)
            self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "locked")

    def test_lock_needs_rollout_date_and_counts_from_it(self):
        self.tenant.subscription_status = "trialing"
        self.tenant.trial_ends_at = datetime.utcnow() - timedelta(days=60)
        self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "read_only")  # no BILLING_LOCK_START
        with patch.dict(os.environ, {"BILLING_LOCK_START": datetime.utcnow().date().isoformat()}):
            self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "read_only")
        with patch.dict(os.environ, {"BILLING_LOCK_START": (datetime.utcnow() - timedelta(days=8)).date().isoformat()}):
            self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "locked")

    def test_read_only_allows_viewing_and_billing_but_not_writes(self):
        self.tenant.trial_ends_at = self.tenant.current_period_end = datetime.utcnow() - timedelta(days=1)
        db.session.commit()
        self.assertEqual(self._lead(self.headers).status_code, 402)
        self.assertEqual(self.client.get("/api/leads/", headers=self.employee_headers).status_code, 200)
        self.assertEqual(self.client.get("/api/billing/status", headers=self.headers).status_code, 200)

    def test_locked_blocks_everything_but_billing_for_admin_and_employee(self):
        self.tenant.trial_ends_at = self.tenant.current_period_end = datetime.utcnow() - timedelta(days=30)
        db.session.commit()
        with patch.dict(os.environ, {"BILLING_LOCK_START": "2020-01-01"}):
            for headers in (self.headers, self.employee_headers):
                response = self.client.get("/api/leads/", headers=headers)
                self.assertEqual((response.status_code, response.get_json()["code"]), (402, "SUBSCRIPTION_LOCKED"))
            subscription = self.client.get("/api/billing/subscription", headers=self.employee_headers).get_json()
            self.assertTrue(subscription["locked"])
            self.assertEqual(self.client.get("/api/billing/status", headers=self.headers).status_code, 200)
            self.assertEqual(self.client.get("/api/auth/me", headers=self.employee_headers).status_code, 200)

    def test_exempt_workspace_is_never_locked(self):
        self.tenant.billing_exempt = True
        self.tenant.subscription_status = "expired"
        self.tenant.current_period_end = datetime.utcnow() - timedelta(days=90)
        with patch.dict(os.environ, {"BILLING_LOCK_START": "2020-01-01"}):
            self.assertEqual(billing_access.evaluate(self.tenant)["phase"], "full")

    def test_payment_page_customer_gets_expiry_banner(self):
        self.tenant.entitlement_version = "legacy_v1"
        self.tenant.subscription_status = "active"
        self.tenant.plan_code = "pro"
        self.tenant.current_period_end = datetime.utcnow() + timedelta(days=5)
        db.session.commit()
        banner = self.client.get("/api/billing/subscription", headers=self.headers).get_json()["banner"]
        self.assertEqual(banner["kind"], "expiring")
        self.assertIn("Set up autopay to continue", banner["message"])

    def test_trial_banner(self):
        banner = self.client.get("/api/billing/subscription", headers=self.headers).get_json()["banner"]
        self.assertEqual(banner["kind"], "trial")
        self.assertIn("set up autopay", banner["message"])


class ChangeFlowTests(AutopayTestCase):
    @patch("services.razorpay_service.update_subscription", return_value={"id": "sub_1", "status": "active"})
    def test_card_upgrade_patches_now_and_unlocks(self, update):
        self._paid(sub_id="sub_1", plan="growth", method="card")
        preview = self.client.get("/api/billing/preview?plan=pro", headers=self.headers).get_json()
        self.assertEqual((preview["direction"], preview["mode"], preview["was_display"]), ("upgrade", "update", "₹3,538.82"))
        response = self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "pro"})
        self.assertEqual(response.get_json()["mode"], "updated")
        update.assert_called_once_with("sub_1", "plan_pro_m", "now")
        self.assertEqual(db.session.get(Tenant, 7).plan_code, "pro")

    @patch("services.razorpay_service.update_subscription", return_value={"id": "sub_1", "status": "active"})
    def test_card_downgrade_waits_for_cycle_end(self, update):
        self._paid(sub_id="sub_1", plan="pro", method="card")
        self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "starter"})
        update.assert_called_once_with("sub_1", "plan_starter_m", "cycle_end")
        self.assertEqual(db.session.get(Tenant, 7).plan_code, "pro")
        row = CrmSubscription.query.one()
        self.assertEqual(row.scheduled_plan_code, "starter")
        # Razorpay applies it at cycle end and tells us via the subscription plan.
        self._event("evt_u", "subscription.charged", self._entity("sub_1", "active", plan_id="plan_starter_m", method="card"),
                    payment={"id": "pay_s", "status": "captured", "amount": 117_882})
        self.assertEqual((db.session.get(Tenant, 7).plan_code, CrmSubscription.query.one().scheduled_plan_code), ("starter", None))

    @patch("services.razorpay_service.cancel_subscription", return_value={})
    @patch("services.razorpay_service.update_subscription", side_effect=AssertionError("UPI cannot be patched"))
    @patch("services.razorpay_service.create_subscription", return_value={"id": "sub_new", "status": "created"})
    def test_upi_upgrade_creates_new_subscription_then_retires_old(self, create, _update, cancel):
        old = self._paid(sub_id="sub_old", plan="growth", method="upi")
        data = self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "pro"}).get_json()
        self.assertEqual((data["mode"], data["subscription_id"]), ("checkout", "sub_new"))
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["start_at"], old.current_period_end)
        self.assertEqual(kwargs["notes"]["replaces"], "sub_old")
        cancel.assert_not_called()  # nothing is cancelled before the new mandate exists
        self.assertEqual(db.session.get(Tenant, 7).plan_code, "growth")
        self._event("evt_auth", "subscription.authenticated",
                    self._entity("sub_new", "authenticated", plan_id="plan_pro_m", notes={"app": "crm", "workspace_id": "7", "replaces": "sub_old"}))
        cancel.assert_called_once_with("sub_old", cancel_at_cycle_end=True)
        tenant = db.session.get(Tenant, 7)
        self.assertEqual((tenant.plan_code, tenant.subscription_status), ("pro", "active"))  # unlocked now

    @patch("services.razorpay_service.cancel_subscription", return_value={})
    @patch("services.razorpay_service.create_subscription", return_value={"id": "sub_down", "status": "created"})
    def test_upi_downgrade_applies_from_next_charge(self, _create, _cancel):
        self._paid(sub_id="sub_old", plan="pro", method="emandate")
        self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "starter"})
        self._event("evt_auth", "subscription.authenticated",
                    self._entity("sub_down", "authenticated", plan_id="plan_starter_m"))
        self.assertEqual(db.session.get(Tenant, 7).plan_code, "pro")
        self.assertEqual(CrmSubscription.query.filter_by(razorpay_subscription_id="sub_old").one().scheduled_plan_code, "starter")

    @patch("services.razorpay_service.cancel_subscription", return_value={})
    def test_turn_off_autopay_cancels_at_cycle_end(self, cancel):
        self._paid(sub_id="sub_1")
        response = self.client.post("/api/billing/cancel", headers=self.headers, json={})
        self.assertEqual(response.status_code, 200, response.get_json())
        cancel.assert_called_once_with("sub_1", cancel_at_cycle_end=True)
        self.assertEqual(db.session.get(Tenant, 7).subscription_status, "active")


class LegacyProtectionTests(AutopayTestCase):
    @patch("services.razorpay_service.cancel_subscription", side_effect=AssertionError("legacy cancelled"))
    @patch("services.razorpay_service.update_subscription", side_effect=AssertionError("legacy patched"))
    @patch("services.razorpay_service.fetch_plan", return_value={"item": {"amount": 294_882}})
    def test_webhooks_and_reconcile_never_touch_legacy_subscriptions(self, _plan, _update, _cancel):
        self._legacy_row()
        entity = self._entity("sub_legacy", "active", plan_id="plan_TynyXfHvl6KA6d", method="card",
                              notes={"product": "crm", "tenant_id": "7"})
        self._event("evt_l1", "subscription.charged", entity,
                    payment={"id": "pay_l1", "status": "captured", "amount": 294_882})
        with patch("services.razorpay_service.fetch_subscription", return_value=entity):
            autopay_service.reconcile()
        row = CrmSubscription.query.one()
        self.assertTrue(row.is_legacy)
        self.assertEqual((row.plan_code, row.amount_paise, row.razorpay_plan_id), ("pro", 294_882, "plan_TynyXfHvl6KA6d"))
        tenant = db.session.get(Tenant, 7)
        self.assertEqual((tenant.entitlement_version, tenant.plan_code, tenant.subscription_status), ("legacy_v1", "pro", "active"))
        self.assertEqual(CrmBillingPayment.query.one().amount_paise, 294_882)

    @patch("services.razorpay_service.cancel_subscription", return_value={})
    @patch("services.razorpay_service.update_subscription", side_effect=AssertionError("legacy patched"))
    @patch("services.razorpay_service.create_subscription", return_value={"id": "sub_v2", "status": "created"})
    def test_legacy_change_uses_a_new_subscription_and_cancels_old_only_after_authentication(self, create, _update, cancel):
        self._legacy_row()
        self.client.post("/api/billing/subscribe", headers=self.headers, json={"plan": "growth"})
        self.assertEqual(create.call_args.args[0], "plan_growth_m")
        cancel.assert_not_called()
        self._event("evt_v2", "subscription.authenticated", self._entity("sub_v2", "authenticated", plan_id="plan_growth_m"))
        cancel.assert_called_once_with("sub_legacy", cancel_at_cycle_end=True)
        legacy = CrmSubscription.query.filter_by(razorpay_subscription_id="sub_legacy").one()
        self.assertEqual((legacy.plan_code, legacy.amount_paise), ("pro", None))  # never repriced
        tenant = db.session.get(Tenant, 7)
        self.assertEqual((tenant.entitlement_version, tenant.plan_code), ("catalog_v2", "growth"))


if __name__ == "__main__":
    unittest.main()
