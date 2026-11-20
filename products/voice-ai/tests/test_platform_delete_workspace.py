"""20 Nov 2026: platform admin can delete (close) a workspace safely."""

import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.api import platform_admin as pa
from app.services import entitlement_service, number_slot_service


class Cursor:
    def __init__(self, tenant):
        self.tenant = tenant
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchone(self):
        return self.tenant


class Db:
    def __init__(self, tenant):
        self.cur = Cursor(tenant)
        self.committed = False

    def cursor(self):
        return self.cur

    def commit(self):
        self.committed = True


ADMIN = {"id": 1}


def tenant(**kw):
    return {"id": 77, "slug": "vini-s-workspace", "status": "active", "subscription_status": "pending_approval", **kw}


class DeleteWorkspaceTests(unittest.TestCase):
    def run_delete(self, t, slug="vini-s-workspace", numbers=(), slots=0):
        db = Db(t)
        with patch.dict(os.environ, {"PLATFORM_ADMIN_TENANT_IDS": "42"}), \
             patch.object(number_slot_service, "numbers_held", return_value=list(numbers)), \
             patch.object(number_slot_service, "live_slot_count", return_value=slots):
            result = pa.delete_workspace(77, pa.DeleteIn(confirm_slug=slug), admin=ADMIN, db=db)
        return result, db

    def test_pending_signup_is_closed_users_blocked_and_logged(self):
        result, db = self.run_delete(tenant())
        sql = " ".join(q for q, _ in db.cur.executed)
        self.assertIn("UPDATE tenants SET status=%s, subscription_status='canceled'", sql)
        self.assertIn("UPDATE app_users SET is_active=0 WHERE tenant_id=%s", sql)
        self.assertIn("INSERT INTO audit_logs", sql)
        self.assertTrue(db.committed)
        self.assertIn("deleted", result["message"])

    def test_history_is_never_deleted(self):
        _, db = self.run_delete(tenant())
        for sql, _ in db.cur.executed:
            self.assertFalse(sql.lstrip().upper().startswith("DELETE"), sql)

    def assert_refused(self, status, **kw):
        with self.assertRaises(HTTPException) as ctx:
            self.run_delete(**kw)
        self.assertEqual(ctx.exception.status_code, status)
        return ctx.exception.detail

    def test_slug_must_be_typed_exactly(self):
        self.assert_refused(422, t=tenant(), slug="vini")

    def test_refuses_our_own_workspace(self):
        self.assertIn("own workspace", self.assert_refused(409, t=tenant(id=42)))

    def test_refuses_paid_plan_and_numbers_and_slots(self):
        self.assertIn("paid plan", self.assert_refused(409, t=tenant(subscription_status="active")))
        self.assertIn("phone numbers", self.assert_refused(409, t=tenant(), numbers=[{"provisioned_number": "91..."}]))
        self.assertIn("number slots", self.assert_refused(409, t=tenant(), slots=1))

    def test_already_deleted_and_missing(self):
        self.assert_refused(409, t=tenant(status="deleted"))
        self.assert_refused(404, t=None)

    def test_route_is_platform_admin_only(self):
        route = next(r for r in pa.router.routes if r.path == "/platform/tenants/{tenant_id}/delete")
        self.assertIn(pa.current_platform_admin, [d.call for d in route.dependant.dependencies])


class DeletedWorkspaceCannotDialTests(unittest.TestCase):
    def test_deleted_workspace_blocked_even_on_legacy_unlimited_plan(self):
        db = Db({"status": "deleted", "plan_code": "legacy", "subscription_status": "canceled",
                 "monthly_call_limit": 0, "monthly_minute_limit": 0,
                 "current_period_start": None, "current_period_end": None})
        self.assertEqual(entitlement_service.check_call_quota(db, 77), "subscription_inactive")

    def test_active_legacy_workspace_still_unlimited(self):
        db = Db({"status": "active", "plan_code": "legacy", "subscription_status": "active",
                 "monthly_call_limit": 0, "monthly_minute_limit": 0,
                 "current_period_start": None, "current_period_end": None})
        self.assertIsNone(entitlement_service.check_call_quota(db, 77))


if __name__ == "__main__":
    unittest.main()
