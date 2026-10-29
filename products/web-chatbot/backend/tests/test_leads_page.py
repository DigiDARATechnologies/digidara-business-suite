import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from database import SessionLocal
from main import app
from models import Conversation, Lead
from rate_limit import auth_limiter

T0 = datetime(2026, 10, 1, 9, 0, 0)


class LeadsPageTests(unittest.TestCase):
    def signup(self, name):
        res = self.client.post("/api/auth/signup", json={"business_name": name, "email": f"pg-{uuid.uuid4().hex}@example.com", "password": "Passw0rd!x"})
        headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
        return headers, self.client.get("/api/auth/tenant", headers=headers).json()["id"]

    def add_leads(self, tenant_id, agent_id, n, channel, score):
        ids = []
        with SessionLocal() as db:
            for i in range(n):
                conv = Conversation(tenant_id=tenant_id, agent_id=agent_id, channel=channel, visitor_id=f"v-{uuid.uuid4().hex[:8]}", created_at=T0)
                db.add(conv)
                db.flush()
                lead = Lead(tenant_id=tenant_id, conversation_id=conv.id, channel=channel, stage="New", lead_score=score, created_at=T0 + timedelta(minutes=len(ids)))
                db.add(lead)
                db.flush()
                ids.append(lead.id)
            db.commit()
        return ids

    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        self.h1, self.t1 = self.signup("Shop One")
        self.h2, self.t2 = self.signup("Shop Two")
        agent = lambda h: self.client.post("/api/agents", json={"name": "bot", "channel": "website", "tone": "x"}, headers=h).json()["id"]
        a1, a2 = agent(self.h1), agent(self.h2)
        self.hot = self.add_leads(self.t1, a1, 25, "website", "Hot")
        self.warm = self.add_leads(self.t1, a1, 5, "whatsapp", "Warm")
        self.add_leads(self.t2, a2, 3, "website", "Cold")

    def page(self, **q):
        return self.client.get("/api/leads/page", params=q, headers=self.h1).json()

    def test_pages_of_twenty_and_total(self):
        p1 = self.page(limit=20, offset=0)
        p2 = self.page(limit=20, offset=20)
        self.assertEqual(len(p1["items"]), 20)
        self.assertEqual(len(p2["items"]), 10)
        self.assertEqual(p1["total"], 30)
        self.assertFalse({l["id"] for l in p1["items"]} & {l["id"] for l in p2["items"]})

    def test_filters_and_counts(self):
        p = self.page(score="Warm")
        self.assertEqual(p["total"], 5)
        self.assertTrue(all(l["lead_score"] == "Warm" for l in p["items"]))
        self.assertEqual(p["counts"], {"Hot": 25, "Warm": 5, "Cold": 0, "All": 30})
        w = self.page(channel="whatsapp")
        self.assertEqual(w["total"], 5)
        self.assertEqual(w["counts"]["Hot"], 0)

    def test_other_tenants_leads_never_appear(self):
        self.assertEqual(self.page(limit=100)["total"], 30)

    def test_total_is_not_capped_at_100(self):
        agent = self.client.get("/api/agents", headers=self.h1).json()[0]["id"]
        self.add_leads(self.t1, agent, 100, "website", "Cold")
        p = self.page(limit=20, offset=120)
        self.assertEqual(p["total"], 130)
        self.assertEqual(p["counts"]["All"], 130)
        self.assertEqual(p["counts"]["Cold"], 100)
        self.assertEqual(len(p["items"]), 10)

    def test_owner_can_change_score(self):
        lead_id = self.hot[0]
        res = self.client.patch(f"/api/leads/{lead_id}", json={"lead_score": "Cold"}, headers=self.h1)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["lead_score"], "Cold")
        bad = self.client.patch(f"/api/leads/{lead_id}", json={"lead_score": "Lukewarm"}, headers=self.h1)
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(self.client.patch(f"/api/leads/{lead_id}", json={"lead_score": "Hot"}, headers=self.h2).status_code, 404)


if __name__ == "__main__":
    unittest.main()
