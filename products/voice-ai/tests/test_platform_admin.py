"""Platform admin: only admins of DigiDARA's own workspace (PLATFORM_ADMIN_TENANT_IDS) can see every tenant."""
import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.api import platform_admin


class PlatformAccessTests(unittest.TestCase):
    def test_only_tenant_42_admins_by_default(self):
        with patch.dict(os.environ, {"PLATFORM_ADMIN_TENANT_IDS": ""}, clear=False):
            os.environ.pop("PLATFORM_ADMIN_TENANT_IDS")
            self.assertTrue(platform_admin.is_platform_admin({"role_code": "admin", "tenant_id": 42}))
            self.assertFalse(platform_admin.is_platform_admin({"role_code": "agent", "tenant_id": 42}))
            self.assertFalse(platform_admin.is_platform_admin({"role_code": "admin", "tenant_id": 12}))

    def test_configurable_list(self):
        with patch.dict(os.environ, {"PLATFORM_ADMIN_TENANT_IDS": "42, 1"}):
            self.assertTrue(platform_admin.is_platform_admin({"role_code": "admin", "tenant_id": 1}))

    def test_other_workspaces_get_404_not_403(self):
        with patch.dict(os.environ, {"PLATFORM_ADMIN_TENANT_IDS": "42"}):
            with self.assertRaises(HTTPException) as exc:
                platform_admin.current_platform_admin({"role_code": "admin", "tenant_id": 12})
            self.assertEqual(404, exc.exception.status_code)
            self.assertEqual(42, platform_admin.current_platform_admin({"role_code": "admin", "tenant_id": 42})["tenant_id"])


if __name__ == "__main__":
    unittest.main()


class PlatformActionTests(unittest.TestCase):
    def _db(self, *rows):
        from unittest.mock import MagicMock
        db = MagicMock()
        db.cursor.return_value.fetchone.side_effect = list(rows)
        return db

    def test_approve_only_pending_workspaces(self):
        admin = {"id": 1, "role_code": "admin", "tenant_id": 42}
        with self.assertRaises(HTTPException) as exc:
            platform_admin.approve_signup(12, admin=admin, db=self._db({"id": 12, "subscription_status": "trialing"}))
        self.assertEqual(409, exc.exception.status_code)
        db = self._db({"id": 43, "subscription_status": "pending_approval"})
        out = platform_admin.approve_signup(43, admin=admin, db=db)
        self.assertIn("trial", out["message"])
        sqls = [c.args[0] for c in db.cursor.return_value.execute.call_args_list]
        self.assertTrue(any("subscription_status='trialing'" in s for s in sqls))
        self.assertTrue(any("INSERT INTO audit_logs" in s for s in sqls))

    def test_add_minutes_records_a_paid_manual_topup(self):
        db = self._db({"id": 12, "subscription_status": "trialing"})
        platform_admin.add_minutes(12, platform_admin.MinutesIn(minutes=100, note="UPI 123"), admin={"id": 1, "role_code": "admin", "tenant_id": 42}, db=db)
        insert = next(c.args for c in db.cursor.return_value.execute.call_args_list if "INSERT INTO minute_topups" in c.args[0])
        self.assertIn("'paid','manual'", insert[0])
        self.assertEqual((12, 100), insert[1])

    def test_unknown_workspace_is_404(self):
        with self.assertRaises(HTTPException) as exc:
            platform_admin.add_minutes(999, platform_admin.MinutesIn(minutes=10), admin={"id": 1, "role_code": "admin", "tenant_id": 42}, db=self._db(None))
        self.assertEqual(404, exc.exception.status_code)
