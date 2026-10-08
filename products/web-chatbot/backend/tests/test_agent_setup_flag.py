import os
import sys
import unittest
import uuid
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from main import app
from rate_limit import auth_limiter


class AgentSetupFlagTests(unittest.TestCase):
    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        email = f"setup-{uuid.uuid4().hex}@example.com"
        res = self.client.post("/api/auth/signup", json={"business_name": "S", "email": email, "password": "Passw0rd!x"})
        self.headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    def _create(self):
        res = self.client.post(
            "/api/agents", json={"name": "Bot", "channel": "website", "tone": "Friendly"}, headers=self.headers
        )
        self.assertEqual(res.status_code, 201)
        return res.json()

    def test_new_agent_starts_not_set_up(self):
        self.assertFalse(self._create()["setup_completed"])

    def test_owner_can_mark_setup_complete(self):
        agent = self._create()
        res = self.client.patch(f"/api/agents/{agent['id']}", json={"setup_completed": True}, headers=self.headers)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["setup_completed"])
        self.assertTrue(self.client.get(f"/api/agents/{agent['id']}", headers=self.headers).json()["setup_completed"])

    def test_null_does_not_clear_the_flag_or_error(self):
        agent = self._create()
        self.client.patch(f"/api/agents/{agent['id']}", json={"setup_completed": True}, headers=self.headers)
        res = self.client.patch(f"/api/agents/{agent['id']}", json={"setup_completed": None, "tone": "Formal"}, headers=self.headers)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["setup_completed"])
        self.assertEqual(res.json()["tone"], "Formal")


if __name__ == "__main__":
    unittest.main()
