"""Tests that the ChromaDB-backed /knowledge-base admin API (DigiDARA's own
dashboard-chat knowledge base) is restricted to DigiDARA's own workspace,
not visible or editable by customer tenants."""

import unittest

from fastapi import HTTPException

from app.api.rag import _require_digidara_workspace


class RequireDigidaraWorkspaceTests(unittest.TestCase):
    def test_allows_the_digidara_workspace(self):
        admin = {"tenant_id": 42}  # DigiDARA's real workspace owns the shared KB
        self.assertEqual(admin, _require_digidara_workspace(admin))

    def test_rejects_a_customer_tenant(self):
        with self.assertRaises(HTTPException) as raised:
            _require_digidara_workspace({"tenant_id": 1})  # tenant 1 is a test workspace now
        self.assertEqual(403, raised.exception.status_code)

    def test_rejects_when_tenant_id_is_missing(self):
        with self.assertRaises(HTTPException) as raised:
            _require_digidara_workspace({})
        self.assertEqual(403, raised.exception.status_code)


if __name__ == "__main__":
    unittest.main()
