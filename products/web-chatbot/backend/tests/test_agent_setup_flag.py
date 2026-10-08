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

    def test_channel_connected_is_true_for_website_and_false_until_a_channel_is_linked(self):
        website = self._create()
        self.assertTrue(website["channel_connected"])
        res = self.client.post("/api/agents", json={"name": "WA", "channel": "whatsapp", "tone": "Friendly"}, headers=self.headers)
        self.assertFalse(res.json()["channel_connected"])
        listed = {a["channel"]: a["channel_connected"] for a in self.client.get("/api/agents", headers=self.headers).json()}
        self.assertEqual(listed, {"website": True, "whatsapp": False})

        from database import SessionLocal
        from models import WhatsAppConnection

        with SessionLocal() as db:
            db.add(WhatsAppConnection(
                tenant_id=res.json()["tenant_id"], agent_id=res.json()["id"], phone_number_id=uuid.uuid4().hex,
                waba_id="w", access_token="enc",
            ))
            db.commit()
        self.assertTrue(self.client.get(f"/api/agents/{res.json()['id']}", headers=self.headers).json()["channel_connected"])


    def test_setup_checklist_reports_what_is_missing(self):
        website = self._create()
        steps = {i["id"]: i["done"] for i in website["setup_checklist"]}
        self.assertEqual(list(steps), ["settings", "knowledge", "branding", "embed"])
        self.assertFalse(any(steps.values()))

        res = self.client.patch(
            f"/api/agents/{website['id']}",
            json={"rules": "Sell holidays.", "allowed_domains": ["myshop.com"]},
            headers=self.headers,
        )
        done = {i["id"]: i["done"] for i in res.json()["setup_checklist"]}
        self.assertTrue(done["settings"])
        self.assertTrue(done["embed"])
        self.assertFalse(done["knowledge"])

        wa = self.client.post("/api/agents", json={"name": "WA", "channel": "whatsapp", "tone": "Friendly"}, headers=self.headers).json()
        self.assertEqual([i["id"] for i in wa["setup_checklist"]], ["settings", "knowledge", "whatsapp"])
        self.assertFalse(wa["setup_checklist"][-1]["done"])


    def test_owner_can_pause_resume_and_set_the_away_message(self):
        agent = self._create()
        self.assertFalse(agent["paused"])
        res = self.client.patch(
            f"/api/agents/{agent['id']}", json={"paused": True, "paused_message": "  Call +91 98765 43210  "}, headers=self.headers
        )
        self.assertTrue(res.json()["paused"])
        self.assertEqual(res.json()["paused_message"], "Call +91 98765 43210")
        # null never clears the NOT NULL flag
        res = self.client.patch(f"/api/agents/{agent['id']}", json={"paused": None, "tone": "Formal"}, headers=self.headers)
        self.assertTrue(res.json()["paused"])
        res = self.client.patch(f"/api/agents/{agent['id']}", json={"paused": False}, headers=self.headers)
        self.assertFalse(res.json()["paused"])

    def test_widget_config_tells_the_widget_when_paused(self):
        agent = self._create()
        tenant = self.client.get("/api/auth/tenant", headers=self.headers).json()
        url = f"/api/widget/{agent['id']}/config?key={tenant['widget_key']}"
        self.client.patch(f"/api/agents/{agent['id']}", json={"allowed_domains": ["example.com"]}, headers=self.headers)
        origin = {"Origin": "https://example.com"}
        self.assertFalse(self.client.get(url, headers=origin).json()["paused"])
        self.client.patch(f"/api/agents/{agent['id']}", json={"paused": True, "paused_message": "Away"}, headers=self.headers)
        cfg = self.client.get(url, headers=origin).json()
        self.assertTrue(cfg["paused"])
        self.assertEqual(cfg["paused_message"], "Away")


if __name__ == "__main__":
    unittest.main()
