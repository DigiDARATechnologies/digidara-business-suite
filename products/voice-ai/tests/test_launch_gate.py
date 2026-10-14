"""Pre-launch gates: new workspaces await approval; checkout is off on Razorpay test keys."""
import os
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import billing
from app.services import entitlement_service


def _db(row):
    cursor = MagicMock()
    cursor.fetchone.return_value = row
    db = MagicMock()
    db.cursor.return_value = cursor
    return db


class SignupApprovalTest(unittest.TestCase):
    def test_new_workspace_status_follows_flag(self):
        with patch.dict(os.environ, {"SIGNUP_APPROVAL_REQUIRED": "true"}):
            self.assertEqual(entitlement_service.new_workspace_status(), "pending_approval")
        with patch.dict(os.environ, {"SIGNUP_APPROVAL_REQUIRED": ""}):
            self.assertEqual(entitlement_service.new_workspace_status(), "trialing")

    def test_pending_workspace_cannot_call(self):
        db = _db({"subscription_status": "pending_approval", "monthly_call_limit": 0, "monthly_minute_limit": 50,
                  "current_period_start": None, "current_period_end": None})
        self.assertEqual(entitlement_service.check_call_quota(db, 7), "approval_pending")


class CheckoutGateTest(unittest.TestCase):
    def test_test_keys_disable_checkout_by_default(self):
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_test_abc", "BILLING_CHECKOUT_ENABLED": ""}):
            self.assertFalse(billing.checkout_enabled())
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_live_abc", "BILLING_CHECKOUT_ENABLED": ""}):
            self.assertTrue(billing.checkout_enabled())

    def test_explicit_flag_overrides(self):
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_test_abc", "BILLING_CHECKOUT_ENABLED": "true"}):
            self.assertTrue(billing.checkout_enabled())
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_live_abc", "BILLING_CHECKOUT_ENABLED": "false"}):
            self.assertFalse(billing.checkout_enabled())

    def test_checkout_endpoint_refuses_before_touching_db(self):
        db = MagicMock()
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_test_abc", "BILLING_CHECKOUT_ENABLED": ""}):
            with self.assertRaises(HTTPException) as exc:
                billing.create_checkout(MagicMock(plan_code="pro"), admin={"tenant_id": 7, "user_id": 1}, db=db)
        self.assertEqual(exc.exception.status_code, 503)
        db.cursor.assert_not_called()


if __name__ == "__main__":
    unittest.main()


class PendingSignupInsertTest(unittest.TestCase):
    def test_signup_inserts_pending_status_when_approval_required(self):
        from app.services import workspace_service
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.return_value = None
        cursor.execute.side_effect = lambda sql, _params=(): setattr(cursor, "lastrowid", 9)
        with patch.object(workspace_service, "hash_password", return_value="hash"), \
                patch.dict(os.environ, {"SIGNUP_APPROVAL_REQUIRED": "true"}):
            workspace_service.create_workspace_with_admin(
                db, tenant_name="Acme", workspace_slug="acme", admin_name="A",
                admin_email="a@acme.example", admin_password="x" * 12,
            )
        insert = next(c for c in cursor.execute.call_args_list if "INSERT INTO tenants" in c.args[0])
        self.assertEqual("pending_approval", insert.args[1][2])


class PlanLookupTest(unittest.TestCase):
    def test_plan_for_tenant_avoids_cross_collation_join(self):
        from app.services import plan_service
        cursor = MagicMock()
        cursor.fetchone.side_effect = [{"plan_code": "pro"}, {"code": "pro", "campaign_limit": None}]
        db = MagicMock(); db.cursor.return_value = cursor
        self.assertEqual("pro", plan_service.plan_for_tenant(db, 7)["code"])
        for call in cursor.execute.call_args_list:
            self.assertNotIn("JOIN", call.args[0].upper())

    def test_trial_tenant_has_no_paid_plan(self):
        from app.services import plan_service
        cursor = MagicMock(); cursor.fetchone.return_value = None
        db = MagicMock(); db.cursor.return_value = cursor
        self.assertIsNone(plan_service.plan_for_tenant(db, 7))
        self.assertEqual(1, cursor.execute.call_count)
