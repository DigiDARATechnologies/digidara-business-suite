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
