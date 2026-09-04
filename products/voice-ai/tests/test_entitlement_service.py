"""Tests for the per-call subscription/quota gate
(app.services.entitlement_service.check_call_quota), wired into
telephony_service.start_outbound_call right after the existing
is_suppressed check."""

import unittest
from datetime import datetime
from unittest.mock import MagicMock

from app.services.entitlement_service import check_call_quota


class CheckCallQuotaTests(unittest.TestCase):
    def _db(self, org_row, count_row=None):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.side_effect = [org_row, count_row] if count_row is not None else [org_row]
        return db

    def test_active_subscription_under_quota_is_allowed(self):
        db = self._db(
            {"subscription_status": "active", "monthly_call_limit": 500, "current_period_start": None},
            {"total": 10},
        )
        self.assertIsNone(check_call_quota(db, 42))

    def test_trialing_subscription_under_quota_is_allowed(self):
        db = self._db(
            {"subscription_status": "trialing", "monthly_call_limit": 500, "current_period_start": None},
            {"total": 0},
        )
        self.assertIsNone(check_call_quota(db, 42))

    def test_past_due_subscription_is_blocked_before_counting_calls(self):
        db = self._db({"subscription_status": "past_due", "monthly_call_limit": 500, "current_period_start": None})
        self.assertEqual("subscription_inactive", check_call_quota(db, 42))

    def test_missing_organization_row_is_blocked(self):
        db = self._db(None)
        self.assertEqual("subscription_inactive", check_call_quota(db, 42))

    def test_quota_met_or_exceeded_is_blocked(self):
        db = self._db(
            {"subscription_status": "active", "monthly_call_limit": 100, "current_period_start": None},
            {"total": 100},
        )
        self.assertEqual("quota_exceeded", check_call_quota(db, 42))

    def test_zero_or_missing_limit_means_unlimited(self):
        db = self._db({"subscription_status": "active", "monthly_call_limit": 0, "current_period_start": None})
        self.assertIsNone(check_call_quota(db, 42))

    def test_uses_real_billing_period_start_when_a_subscription_exists(self):
        period_start = datetime(2026, 8, 1)
        db = self._db(
            {"subscription_status": "active", "monthly_call_limit": 500, "current_period_start": period_start},
            {"total": 1},
        )
        check_call_quota(db, 42)
        count_call = db.cursor.return_value.execute.call_args_list[-1]
        self.assertEqual(period_start, count_call.args[1][1])


if __name__ == "__main__":
    unittest.main()
