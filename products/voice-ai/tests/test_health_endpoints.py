import unittest
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.database.db import get_db
from app.main import app


class HealthEndpointTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        app.dependency_overrides[get_db] = lambda: self.db
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app, raise_server_exceptions=False)

    def test_health_is_a_public_liveness_probe(self):
        response = self.client.get("/health")

        self.assertEqual(200, response.status_code)
        self.assertEqual({"status": "ok"}, response.json())
        self.db.cursor.assert_not_called()

    def test_readyz_checks_database_before_reporting_ready(self):
        response = self.client.get("/readyz")

        self.assertEqual(200, response.status_code)
        self.assertEqual({"status": "ready"}, response.json())
        self.db.cursor.return_value.execute.assert_called_once_with("SELECT 1")

    def test_readyz_is_unready_when_the_database_check_fails(self):
        self.db.cursor.return_value.execute.side_effect = RuntimeError("db unavailable")

        response = self.client.get("/readyz")

        self.assertEqual(500, response.status_code)


if __name__ == "__main__":
    unittest.main()
