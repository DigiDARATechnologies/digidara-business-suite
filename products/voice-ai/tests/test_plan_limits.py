"""Approved launch plans: catalogue, minute quota and seat/campaign/number limits."""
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
    # plan_for_tenant reads the tenant's plan_code first, then the plan row.
    if values and isinstance(values[0], dict) and "code" in values[0]:
        values.insert(0, {"plan_code": values[0]["code"]})
    db.cursor.return_value.fetchone.side_effect = values
    return db


class CatalogueTests(unittest.TestCase):
    def test_prices_and_allowances_match_the_approved_plan(self):
        table = {p["code"]: (p["price_inr_paise"] // 100, p["monthly_minute_limit"], p["seat_limit"]) for p in PLAN_CATALOG}
        self.assertEqual(table, {"starter": (2499, 500, 2), "pro": (7999, 2000, 5), "premium": (19999, 6000, 20)})

    def test_overage_rates(self):
        self.assertEqual([p["overage_paise_per_min"] for p in PLAN_CATALOG], [600, 500, 400])


class MinuteQuotaTests(unittest.TestCase):
    def _org(self, **overrides):
        org = {"subscription_status": "active", "monthly_call_limit": 0, "monthly_minute_limit": 500,
               "current_period_start": None, "current_period_end": datetime.utcnow() + timedelta(days=10)}
        org.update(overrides)
        return org

    def test_minutes_left_allows_the_call(self):
        with patch("app.services.plan_service.minutes_used", return_value=499):
            self.assertIsNone(entitlement_service.check_call_quota(_db(self._org()), 42))

    def test_used_up_minutes_block_the_call(self):
        with patch("app.services.plan_service.minutes_used", return_value=500):
            self.assertEqual(entitlement_service.check_call_quota(_db(self._org()), 42), "quota_exceeded")

    def test_workspace_without_minutes_still_counts_calls(self):
        db = _db(self._org(monthly_minute_limit=None, monthly_call_limit=100), {"total": 100})
        self.assertEqual(entitlement_service.check_call_quota(db, 42), "quota_exceeded")

    def test_trial_gets_fifty_minutes(self):
        self.assertEqual(entitlement_service.trial_minutes(), 50)

    def test_minutes_round_each_call_up(self):
        db = _db({"minutes": 3})
        self.assertEqual(plan_service.minutes_used(db, 42, datetime.utcnow()), 3)
        self.assertIn("CEIL(", db.cursor.return_value.execute.call_args.args[0])


class LimitTests(unittest.TestCase):
    def test_seat_limit(self):
        with self.assertRaises(PlanLimitError):
            plan_service.check_seat_available(_db(STARTER, {"total": 2}), 42)
        plan_service.check_seat_available(_db(STARTER, {"total": 1}), 42)

    def test_starter_has_one_campaign_and_pro_is_unlimited(self):
        with self.assertRaises(PlanLimitError):
            plan_service.check_campaign_available(_db(STARTER, {"total": 1}), 42)
        plan_service.check_campaign_available(_db(PRO), 42)

    def test_starter_uses_the_shared_number_and_pro_gets_one(self):
        with self.assertRaises(PlanLimitError):
            plan_service.check_phone_number_available(_db(STARTER), 42)
        plan_service.check_phone_number_available(_db(PRO, {"total": 0}), 42)
        with self.assertRaises(PlanLimitError):
            plan_service.check_phone_number_available(_db(PRO, {"total": 1}), 42)

    def test_trial_and_legacy_workspaces_are_not_limited_here(self):
        plan_service.check_seat_available(_db(None), 42)
        plan_service.check_campaign_available(_db(None), 42)
        plan_service.check_phone_number_available(_db(None), 42)


if __name__ == "__main__":
    unittest.main()
