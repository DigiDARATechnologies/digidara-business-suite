"""Approved launch plans: catalogue, minute quota and seat/campaign/number limits."""
import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from app.services import entitlement_service, plan_service
from app.services.plan_service import PLAN_CATALOG, PlanLimitError

STARTER = next(plan for plan in PLAN_CATALOG if plan["code"] == "starter")
PRO = next(plan for plan in PLAN_CATALOG if plan["code"] == "pro")


def _db(*fetchone_values):
    db = MagicMock()
    values = list(fetchone_values)
    # limits_for_tenant reads the tenant's plan_code + status (a plan dict here
    # stands for "an active subscription to that plan").
    if values and isinstance(values[0], dict) and "code" in values[0]:
        values[0] = {"plan_code": values[0]["code"], "subscription_status": "active"}
    db.cursor.return_value.fetchone.side_effect = values
    return db


class CatalogueTests(unittest.TestCase):
    def test_prices_and_allowances_match_the_approved_plan(self):
        table = {p["code"]: (p["price_inr_paise"] // 100, p["monthly_minute_limit"], p["seat_limit"]) for p in PLAN_CATALOG}
        self.assertEqual(table, {"starter": (1499, 200, 1), "pro": (4999, 700, 2), "growth_2026": (7999, 1150, 3), "premium": (12999, 1900, 3)})

    def test_overage_rates(self):
        self.assertEqual([p["overage_paise_per_min"] for p in PLAN_CATALOG], [900, 800, 800, 750])


class MinuteQuotaTests(unittest.TestCase):
    def _org(self, **overrides):
        org = {"subscription_status": "active", "monthly_call_limit": 0, "monthly_minute_limit": 500,
               "current_period_start": None, "current_period_end": datetime.utcnow() + timedelta(days=10)}
        org.update(overrides)
        return org

    def test_minutes_left_allows_the_call(self):
        with patch("app.services.plan_service.minutes_used", return_value=499), patch("app.services.plan_service.topup_minutes", return_value=0):
            self.assertIsNone(entitlement_service.check_call_quota(_db(self._org()), 42))

    def test_used_up_minutes_block_the_call(self):
        with patch("app.services.plan_service.minutes_used", return_value=500), patch("app.services.plan_service.topup_minutes", return_value=0):
            self.assertEqual(entitlement_service.check_call_quota(_db(self._org()), 42), "quota_exceeded")

    def test_workspace_without_minutes_still_counts_calls(self):
        db = _db(self._org(monthly_minute_limit=None, monthly_call_limit=100), {"total": 100})
        self.assertEqual(entitlement_service.check_call_quota(db, 42), "quota_exceeded")

    def test_trial_gets_thirty_minutes(self):
        self.assertEqual(entitlement_service.trial_minutes(), 30)

    def test_minutes_round_each_call_up(self):
        db = _db({"minutes": 3})
        self.assertEqual(plan_service.minutes_used(db, 42, datetime.utcnow()), 3)
        self.assertIn("CEIL(", db.cursor.return_value.execute.call_args.args[0])


class LimitTests(unittest.TestCase):
    def test_seat_limit(self):
        with self.assertRaises(PlanLimitError):
            plan_service.check_seat_available(_db(STARTER, {"total": 2}), 42)
        plan_service.check_seat_available(_db(STARTER, {"total": 0}), 42)

    def test_starter_has_one_campaign_and_pro_is_unlimited(self):
        with self.assertRaises(PlanLimitError):
            plan_service.check_campaign_available(_db(STARTER, {"total": 2}), 42)
        plan_service.check_campaign_available(_db(PRO, {"total": 9}), 42)

    def test_numbers_are_a_paid_add_on_on_every_plan(self):
        # fetchone: tenant slots row, then provisioned-number count
        db = MagicMock(); db.cursor.return_value.fetchone.side_effect = [{"total": 0}, {"total": 0}]
        with self.assertRaises(PlanLimitError):
            plan_service.check_phone_number_available(db, 42)
        db = MagicMock(); db.cursor.return_value.fetchone.side_effect = [{"total": 1}, {"total": 0}]
        plan_service.check_phone_number_available(db, 42)
        db = MagicMock(); db.cursor.return_value.fetchone.side_effect = [{"total": 1}, {"total": 1}]
        with self.assertRaises(PlanLimitError):
            plan_service.check_phone_number_available(db, 42)

    def test_no_plan_includes_a_number_and_price_is_configurable(self):
        self.assertEqual([p["phone_number_limit"] for p in PLAN_CATALOG], [0, 0, 0, 0])
        with patch.dict(os.environ, {"PHONE_NUMBER_PRICE_PAISE": ""}):
            self.assertEqual(plan_service.phone_number_price_paise(), 29_900)
        with patch.dict(os.environ, {"PHONE_NUMBER_PRICE_PAISE": "24900"}):
            self.assertEqual(plan_service.phone_number_price_paise(), 24_900)

    def test_trial_gets_pro_limits_and_legacy_is_unlimited(self):
        trial = {"plan_code": "professional", "subscription_status": "trialing"}
        with self.assertRaises(PlanLimitError):
            plan_service.check_seat_available(_db(trial, {"total": 5}), 42)
        plan_service.check_campaign_available(_db(trial, {"total": 9}), 42)
        plan_service.check_bulk_calling_available(_db(trial), 42)
        legacy = {"plan_code": "legacy", "subscription_status": "trialing"}
        plan_service.check_seat_available(_db(legacy), 42)
        plan_service.check_campaign_available(_db(legacy), 42)

    def test_ended_trial_falls_back_to_starter(self):
        ended = {"plan_code": "professional", "subscription_status": "expired"}
        with self.assertRaises(PlanLimitError):
            plan_service.check_campaign_available(_db(ended, {"total": 2}), 42)

    def test_bulk_calling_needs_pro(self):
        with self.assertRaises(PlanLimitError):
            plan_service.check_bulk_calling_available(_db(STARTER), 42)
        plan_service.check_bulk_calling_available(_db(PRO), 42)

    def test_legacy_workspace_is_never_quota_blocked(self):
        org = {"plan_code": "legacy", "subscription_status": "trialing", "monthly_call_limit": 100,
               "monthly_minute_limit": None, "current_period_start": None,
               "current_period_end": datetime.utcnow() - timedelta(days=1)}
        self.assertIsNone(entitlement_service.check_call_quota(_db(org), 42))


if __name__ == "__main__":
    unittest.main()


class ApprovedPricingSnapshotTests(unittest.TestCase):
    def test_paid_snapshot_preserves_old_seats_until_renewal(self):
        row = {"plan_code":"pro","subscription_status":"active","pricing_snapshot":{"code":"pro","seat_limit":5,"campaign_limit":None}}
        self.assertEqual(plan_service.limits_for_tenant(_db(row),42)["seat_limit"],5)
        row["pricing_snapshot"] = None
        self.assertEqual(plan_service.limits_for_tenant(_db(row),42)["seat_limit"],2)

    def test_snapshot_cannot_grant_another_plan_or_an_unpaid_workspace(self):
        row={"plan_code":"starter","subscription_status":"active","pricing_snapshot":{"code":"premium","seat_limit":99}}
        self.assertEqual(plan_service.limits_for_tenant(_db(row),42)["seat_limit"],1)
        row["subscription_status"]="expired"
        self.assertEqual(plan_service.limits_for_tenant(_db(row),42)["seat_limit"],1)
