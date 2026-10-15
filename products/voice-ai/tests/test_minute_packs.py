"""Extra-minute packs: priced at the plan's extra-minute rate, added to this
month's allowance, credited once from the Razorpay webhook."""
import os
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import billing
from app.services import entitlement_service, plan_service


def _db(*rows):
    db = MagicMock()
    db.cursor.return_value.fetchone.side_effect = list(rows)
    return db


class PackCatalogueTests(unittest.TestCase):
    def test_packs_use_the_plan_extra_minute_rate(self):
        db = _db({"plan_code": "starter", "subscription_status": "active"})
        packs = plan_service.minute_packs(db, 7)
        self.assertEqual([(p["minutes"], p["price_paise"]) for p in packs], [(100, 70_000), (500, 350_000), (1000, 700_000)])

    def test_trial_packs_use_pro_rate_and_legacy_has_none(self):
        trial = plan_service.minute_packs(_db({"plan_code": "professional", "subscription_status": "trialing"}), 7)
        self.assertEqual(trial[0]["rate_paise"], 600)
        self.assertEqual(plan_service.minute_packs(_db({"plan_code": "legacy", "subscription_status": "trialing"}), 7), [])


class QuotaTests(unittest.TestCase):
    def _org(self):
        return {"plan_code": "starter", "subscription_status": "active", "monthly_call_limit": 0,
                "monthly_minute_limit": 250, "current_period_start": None, "current_period_end": None}

    def test_paid_pack_extends_the_allowance(self):
        with patch.object(plan_service, "minutes_used", return_value=260), \
                patch.object(plan_service, "topup_minutes", return_value=100):
            self.assertIsNone(entitlement_service.check_call_quota(_db(self._org()), 7))

    def test_without_pack_the_call_is_refused(self):
        with patch.object(plan_service, "minutes_used", return_value=260), \
                patch.object(plan_service, "topup_minutes", return_value=0):
            self.assertEqual(entitlement_service.check_call_quota(_db(self._org()), 7), "quota_exceeded")

    def test_topup_counts_only_paid_packs_this_period(self):
        db = _db({"total": 500})
        self.assertEqual(plan_service.topup_minutes(db, 7, datetime(2026, 10, 1)), 500)
        sql = db.cursor.return_value.execute.call_args.args[0]
        self.assertIn("status='paid'", sql)
        self.assertIn("paid_at>=", sql)


class CheckoutTests(unittest.TestCase):
    def test_checkout_closed_on_test_keys(self):
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_test_x", "BILLING_CHECKOUT_ENABLED": ""}):
            with self.assertRaises(HTTPException) as exc:
                billing.buy_minute_pack(billing.MinutePackCheckoutIn(minutes=100), admin={"tenant_id": 7}, db=MagicMock())
        self.assertEqual(exc.exception.status_code, 503)

    def test_unknown_pack_is_rejected(self):
        db = _db({"plan_code": "starter", "subscription_status": "active"})
        with patch.dict(os.environ, {"BILLING_CHECKOUT_ENABLED": "true"}):
            with self.assertRaises(HTTPException) as exc:
                billing.buy_minute_pack(billing.MinutePackCheckoutIn(minutes=123), admin={"tenant_id": 7}, db=db)
        self.assertEqual(exc.exception.status_code, 422)

    def test_order_is_created_at_the_server_price_and_recorded_pending(self):
        db = _db({"plan_code": "pro", "subscription_status": "active"})
        with patch.dict(os.environ, {"BILLING_CHECKOUT_ENABLED": "true"}), \
                patch.object(billing.razorpay_service, "create_order", return_value={"id": "order_X"}) as create, \
                patch.object(billing.razorpay_service, "key_id", return_value="rzp_test_x"):
            out = billing.buy_minute_pack(billing.MinutePackCheckoutIn(minutes=500), admin={"tenant_id": 7}, db=db)
        self.assertEqual(create.call_args.args[0], 300_000)
        self.assertEqual(out["razorpay_order_id"], "order_X")
        insert = db.cursor.return_value.execute.call_args_list[-1].args
        self.assertIn("INSERT INTO minute_topups", insert[0])
        self.assertEqual(insert[1], (7, 500, 300_000, "order_X"))


if __name__ == "__main__":
    unittest.main()
