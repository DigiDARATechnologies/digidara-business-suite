"""BUG-004 / BUG-012: a customer's call history must not depend on the newest 100 logs.

Customer 360 used to filter the newest 100 call logs in the browser, so any
customer whose calls were older simply showed "no calls yet". /calls/logs now
accepts `customer_id` and filters in SQL, tenant-scoped like everything else.
"""

import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.api.auth import current_user
from app.database.db import get_db
from app.main import app
from app.services import call_log_service


class ServiceQueryTests(unittest.TestCase):
    def _cursor(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = []
        return conn, cursor

    def test_customer_filter_is_part_of_the_sql_and_still_tenant_scoped(self):
        conn, cursor = self._cursor()
        call_log_service.get_all_call_logs(conn, 7, skip=20, limit=50, customer_id=33)
        sql, params = cursor.execute.call_args.args
        self.assertIn("tenant_id=%s AND customer_id=%s", sql)
        self.assertEqual((7, 33, 50, 20), params)

    def test_without_a_customer_the_query_is_unchanged(self):
        conn, cursor = self._cursor()
        call_log_service.get_all_call_logs(conn, 7, skip=0, limit=100)
        sql, params = cursor.execute.call_args.args
        self.assertNotIn("customer_id", sql)
        self.assertEqual((7, 100, 0), params)


class EndpointTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[current_user] = lambda: {"tenant_id": 7, "id": 1, "role_code": "admin"}
        app.dependency_overrides[get_db] = lambda: MagicMock()
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app, raise_server_exceptions=False)

    def test_customer_id_is_passed_through(self):
        with patch("app.api.call.call_log_service.get_all_call_logs", return_value=[]) as service, \
             patch("app.services.call_reconciliation_service.reconcile_unstarted_provider_calls"):
            response = self.client.get("/calls/logs", params={"customer_id": 33, "skip": 500, "limit": 500})
        self.assertEqual(200, response.status_code, response.text[:150])
        self.assertEqual({"skip": 500, "limit": 500, "customer_id": 33}, service.call_args.kwargs)

    def test_bad_customer_ids_are_422(self):
        for bad in ("0", "-1", "abc", "99999999999999"):
            with self.subTest(customer_id=bad), patch("app.api.call.call_log_service.get_all_call_logs") as service:
                response = self.client.get("/calls/logs", params={"customer_id": bad})
                self.assertEqual(422, response.status_code)
                service.assert_not_called()


if __name__ == "__main__":
    unittest.main()
