"""BUG-017 (Voice AI Bugs, High, Business logic): entitlement never expired.

Every self-service workspace was a perpetual 10,000-calls-a-month free trial:
`check_call_quota` only looked at status + a call count, `current_period_end`
was never read, and nothing implemented trial expiry. A lapsed subscription kept
dialing unless a Razorpay webhook arrived (and with no webhook secret it never
can). These tests cover the period end, the trial terms handed to new
workspaces, the stale-period-start counting bug and the grandfathering of
workspaces that predate the change.
"""

import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from app.services import entitlement_service, workspace_service
from app.services.entitlement_service import check_call_quota


def _db(org_row, count=0):
    db = MagicMock()
    cursor = MagicMock()
    db.cursor.return_value = cursor
    cursor.fetchone.side_effect = [org_row, {"total": count}]
    return db, cursor


def _org(**overrides):
    row = {"subscription_status": "trialing", "monthly_call_limit": 100, "current_period_start": None, "current_period_end": None}
    row.update(overrides)
    return row


class PeriodEndIsEnforcedTests(unittest.TestCase):
    def test_a_trial_past_its_end_date_is_blocked_before_any_calls_are_counted(self):
        db, cursor = _db(_org(current_period_end=datetime.utcnow() - timedelta(minutes=1)))
        self.assertEqual("subscription_inactive", check_call_quota(db, 1))
        self.assertEqual(1, cursor.execute.call_count, "expired: no call-count query needed")

    def test_a_paid_period_that_has_ended_is_blocked_even_without_a_webhook(self):
        db, _ = _db(_org(subscription_status="active", monthly_call_limit=5000, current_period_end=datetime.utcnow() - timedelta(days=3)))
        self.assertEqual("subscription_inactive", check_call_quota(db, 1))

    def test_a_current_period_is_allowed_up_to_the_limit(self):
        end = datetime.utcnow() + timedelta(days=10)
        db, _ = _db(_org(current_period_end=end), count=99)
        self.assertIsNone(check_call_quota(db, 1))
        db, _ = _db(_org(current_period_end=end), count=100)
        self.assertEqual("quota_exceeded", check_call_quota(db, 1))

    def test_the_period_end_is_exclusive(self):
        with patch.object(entitlement_service, "datetime") as fake:
            end = datetime(2026, 10, 1, 12, 0, 0)
            fake.utcnow.return_value = end
            db, _ = _db(_org(subscription_status="active", current_period_end=end))
            self.assertEqual("subscription_inactive", check_call_quota(db, 1))


class ExistingWorkspacesAreGrandfatheredTests(unittest.TestCase):
    def test_no_period_end_means_unchanged_behaviour(self):
        db, _ = _db(_org(current_period_end=None), count=5)
        self.assertIsNone(check_call_quota(db, 1))

    def test_strict_mode_blocks_a_trialing_tenant_with_no_period_end(self):
        with patch.dict(os.environ, {"ENTITLEMENT_STRICT_PERIOD": "1"}):
            db, _ = _db(_org(current_period_end=None))
            self.assertEqual("subscription_inactive", check_call_quota(db, 1))

    def test_strict_mode_does_not_touch_paid_tenants_or_those_with_an_end_date(self):
        with patch.dict(os.environ, {"ENTITLEMENT_STRICT_PERIOD": "1"}):
            db, _ = _db(_org(subscription_status="active", current_period_end=None), count=1)
            self.assertIsNone(check_call_quota(db, 1))
            db, _ = _db(_org(current_period_end=datetime.utcnow() + timedelta(days=1)), count=1)
            self.assertIsNone(check_call_quota(db, 1))


class StalePeriodStartTests(unittest.TestCase):
    def test_a_stale_period_start_cannot_make_the_count_accumulate_across_months(self):
        now = datetime.utcnow()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        db, cursor = _db(
            _org(subscription_status="active", monthly_call_limit=500,
                 current_period_start=month_start - timedelta(days=120), current_period_end=now + timedelta(days=200)),
            count=1,
        )
        self.assertIsNone(check_call_quota(db, 1))
        self.assertEqual(month_start, cursor.execute.call_args_list[-1].args[1][1])


class TrialTermsTests(unittest.TestCase):
    def test_defaults_are_a_short_trial_with_a_small_allowance(self):
        with patch.dict(os.environ, {}, clear=False):
            for name in ("TRIAL_DAYS", "TRIAL_CALL_LIMIT"):
                os.environ.pop(name, None)
            self.assertEqual((14, 100), entitlement_service.trial_terms())

    def test_terms_are_configurable_and_junk_falls_back(self):
        with patch.dict(os.environ, {"TRIAL_DAYS": "7", "TRIAL_CALL_LIMIT": "25"}):
            self.assertEqual((7, 25), entitlement_service.trial_terms())
        with patch.dict(os.environ, {"TRIAL_DAYS": "soon", "TRIAL_CALL_LIMIT": ""}):
            self.assertEqual((14, 100), entitlement_service.trial_terms())


class NewWorkspacesGetATrialTests(unittest.TestCase):
    def test_signup_creates_the_tenant_with_a_period_end_and_a_trial_sized_limit(self):
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.return_value = None

        def execute(sql, _params=()):
            if "INSERT INTO tenants" in sql:
                cursor.lastrowid = 9
            elif "INSERT INTO app_users" in sql:
                cursor.lastrowid = 3

        cursor.execute.side_effect = execute
        with patch.object(workspace_service, "hash_password", return_value="hash"), patch.dict(os.environ, {"TRIAL_DAYS": "10", "TRIAL_CALL_LIMIT": "40", "SIGNUP_APPROVAL_REQUIRED": ""}):
            workspace_service.create_workspace_with_admin(
                db, tenant_name="Acme", workspace_slug="acme", admin_name="A", admin_email="a@acme.example", admin_password="x" * 12,
            )
        insert = next(c for c in cursor.execute.call_args_list if "INSERT INTO tenants" in c.args[0])
        sql, params = insert.args
        self.assertIn("current_period_end", sql)
        self.assertIn("DATE_ADD(NOW(),INTERVAL %s DAY)", sql)
        self.assertEqual(("Acme", "acme", "trialing", 10, 40, 50), params)  # + trial minutes


if __name__ == "__main__":
    unittest.main()
