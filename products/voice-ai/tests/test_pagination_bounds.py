"""BUG-013 (Voice AI Bugs, Medium): negative/oversized pagination parameters returned HTTP 500.

`skip=-1`, `limit=-5` and huge values went straight into LIMIT/OFFSET; MySQL
rejected them and the request failed with a 500 instead of a 422. They are now
validated at the HTTP boundary, so no query runs for a bad value.
"""

import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.api.auth import current_admin, current_user
from app.api.pagination import MAX_PAGE_SIZE
from app.database.db import get_db
from app.main import app

ENDPOINTS = {
    "customers": "/customers",
    "campaigns": "/campaigns",
    "call logs": "/calls/logs",
    "lead qualifications": "/lead-qualifications",
    "audit logs": "/system/audit-logs",
}
BAD_LIMITS = ["-5", "0", str(MAX_PAGE_SIZE + 1), "1000000", "9" * 25, "abc", "1.5", ""]
BAD_SKIPS = ["-1", "-999999", "9" * 25, "abc", "1.5"]


class PaginationBoundsTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.db.cursor.return_value.fetchall.return_value = []
        self.db.cursor.return_value.fetchone.return_value = None
        user = lambda: {"tenant_id": 1, "id": 1, "role_code": "admin"}
        app.dependency_overrides[current_user] = user
        app.dependency_overrides[current_admin] = user
        app.dependency_overrides[get_db] = lambda: self.db
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app, raise_server_exceptions=False)

    def _get(self, path, **params):
        return self.client.get(path, params=params, follow_redirects=True)

    def test_bad_limits_are_422_and_never_reach_the_database(self):
        for name, path in ENDPOINTS.items():
            for bad in BAD_LIMITS:
                with self.subTest(endpoint=name, limit=bad):
                    self.db.cursor.reset_mock()
                    response = self._get(path, limit=bad)
                    self.assertEqual(422, response.status_code, response.text[:120])
                    self.db.cursor.assert_not_called()

    def test_bad_skips_are_422_and_never_reach_the_database(self):
        for name, path in ENDPOINTS.items():
            if name == "audit logs":
                continue  # /system/audit-logs is limit-only
            for bad in BAD_SKIPS:
                with self.subTest(endpoint=name, skip=bad):
                    self.db.cursor.reset_mock()
                    response = self._get(path, skip=bad)
                    self.assertEqual(422, response.status_code, response.text[:120])
                    self.db.cursor.assert_not_called()

    def test_valid_values_still_work_including_the_boundaries(self):
        with patch("app.api.customer.customer_service.get_all_customers", return_value=[]) as customers, \
             patch("app.api.campaign.campaign_service.get_all_campaigns", return_value=[]) as campaigns:
            for limit in ("1", "100", str(MAX_PAGE_SIZE)):
                for path, service in (("/customers", customers), ("/campaigns", campaigns)):
                    with self.subTest(path=path, limit=limit):
                        response = self._get(path, skip="0", limit=limit)
                        self.assertEqual(200, response.status_code, response.text[:120])
                        self.assertEqual(int(limit), service.call_args.kwargs["limit"])
                        self.assertEqual(0, service.call_args.kwargs["skip"])

    def test_defaults_are_unchanged(self):
        with patch("app.api.customer.customer_service.get_all_customers", return_value=[]) as customers:
            self.assertEqual(200, self._get("/customers").status_code)
        self.assertEqual((0, 100), (customers.call_args.kwargs["skip"], customers.call_args.kwargs["limit"]))


if __name__ == "__main__":
    unittest.main()
