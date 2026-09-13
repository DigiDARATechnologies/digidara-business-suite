"""Tests for the manual CRM-sync trigger (POST /integrations/crm/sync).

Calls the route function directly (not through a full FastAPI TestClient)
to avoid importing app.main's full dependency chain, matching the style
already used for admin-route tests in test_tenant_isolation.py.
"""
import unittest
from unittest.mock import MagicMock, patch

from app.api.integrations import sync_crm_now


class SyncCrmNowTests(unittest.TestCase):
    def test_calls_deliver_pending_scoped_to_the_calling_admins_tenant(self):
        # sync_crm_now imports crm_outbox_service locally inside the
        # function body, so the patch target is the function's home
        # module, not app.api.integrations.
        admin = {"tenant_id": 42}
        db = MagicMock()
        with patch("app.services.crm_outbox_service.deliver_pending", return_value=3) as mocked:
            result = sync_crm_now(admin=admin, db=db)

        mocked.assert_called_once_with(db, tenant_id=42)
        self.assertEqual({"delivered": 3}, result)

    def test_a_different_admins_tenant_id_is_what_gets_scoped(self):
        """Not a fixed/default value -- confirms the endpoint always uses
        *this* request's admin, not some hardcoded or stale tenant."""
        db = MagicMock()
        with patch("app.services.crm_outbox_service.deliver_pending", return_value=0) as mocked:
            sync_crm_now(admin={"tenant_id": 7}, db=db)
        mocked.assert_called_once_with(db, tenant_id=7)


if __name__ == "__main__":
    unittest.main()
