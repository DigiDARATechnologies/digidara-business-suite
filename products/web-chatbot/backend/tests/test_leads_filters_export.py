import csv
import io
import os
import sys
import unittest
import uuid
from datetime import datetime
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from database import SessionLocal
from main import app
from models import Conversation, Lead
from rate_limit import auth_limiter


class LeadsSearchDateExportTests(unittest.TestCase):
    def signup(self, name):
        res = self.client.post("/api/auth/signup", json={"business_name": name, "email": f"ex-{uuid.uuid4().hex}@example.com", "password": "Passw0rd!x"})
        headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
        return headers, self.client.get("/api/auth/tenant", headers=headers).json()["id"]

    def add(self, tenant_id, agent_id, created, **fields):
        with SessionLocal() as db:
            conv = Conversation(tenant_id=tenant_id, agent_id=agent_id, channel=fields.get("channel", "website"), visitor_id=f"v-{uuid.uuid4().hex[:8]}", created_at=created)
            db.add(conv)
            db.flush()
            db.add(Lead(tenant_id=tenant_id, conversation_id=conv.id, created_at=created, **{"channel": "website", "stage": "New", **fields}))
            db.commit()

    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        self.h1, self.t1 = self.signup("Shop One")
        self.h2, self.t2 = self.signup("Shop Two")
        agent = lambda h: self.client.post("/api/agents", json={"name": "bot", "channel": "website", "tone": "x"}, headers=h).json()["id"]
        a1, a2 = agent(self.h1), agent(self.h2)
        self.add(self.t1, a1, datetime(2026, 10, 30, 23, 59, 59), name="Late Oct", phone="+919715270360", lead_score="Hot", stage="New")
        self.add(self.t1, a1, datetime(2026, 11, 1, 0, 0, 0), name="Asha Rao", email="asha@example.com", lead_score="Warm", stage="Contacted", channel="whatsapp")
        self.add(self.t1, a1, datetime(2026, 11, 3, 10, 33, 18), name="=HYPERLINK(\"http://x\")", lead_score="Cold", stage="Won", conversation_summary="Wants 50% off, 100_units")
        self.add(self.t2, a2, datetime(2026, 11, 1, 12, 0, 0), name="Other Tenant")

    def page(self, **q):
        res = self.client.get("/api/leads/page", params=q, headers=self.h1)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def names(self, **q):
        return sorted(l["name"] for l in self.page(**q)["items"])

    def test_search_matches_name_email_phone_and_stays_in_tenant(self):
        self.assertEqual(self.names(q="asha"), ["Asha Rao"])
        self.assertEqual(self.names(q="example.com"), ["Asha Rao"])
        self.assertEqual(self.names(q="97152"), ["Late Oct"])
        self.assertEqual(self.names(q="Other"), [])

    def test_search_treats_percent_and_underscore_literally(self):
        self.assertEqual(self.names(q="%"), [])
        self.assertEqual(self.names(q="_"), [])

    def test_stage_and_date_filters_include_both_end_days(self):
        self.assertEqual(self.names(stage="Contacted"), ["Asha Rao"])
        self.assertEqual(self.names(date_from="2026-11-01", date_to="2026-11-03"), sorted(['=HYPERLINK("http://x")', "Asha Rao"]))
        self.assertEqual(self.names(date_from="2026-10-30", date_to="2026-10-30"), ["Late Oct"])
        self.assertEqual(self.names(date_from="2026-11-02"), ['=HYPERLINK("http://x")'])

    def test_counts_follow_filters_but_not_score(self):
        p = self.page(date_from="2026-11-01", score="Hot")
        self.assertEqual(p["total"], 0)
        self.assertEqual(p["counts"], {"Hot": 0, "Warm": 1, "Cold": 1, "All": 2})

    def test_reversed_dates_are_rejected(self):
        res = self.client.get("/api/leads/page", params={"date_from": "2026-11-03", "date_to": "2026-11-01"}, headers=self.h1)
        self.assertEqual(res.status_code, 400)
        res = self.client.get("/api/leads/export", params={"date_from": "2026-11-03", "date_to": "2026-11-01"}, headers=self.h1)
        self.assertEqual(res.status_code, 400)

    def export_rows(self, **q):
        res = self.client.get("/api/leads/export", params=q, headers=self.h1)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn("text/csv", res.headers["content-type"])
        self.assertIn("attachment", res.headers["content-disposition"])
        return res, list(csv.reader(io.StringIO(res.content.decode("utf-8-sig"))))

    def test_export_respects_date_range_and_tenant(self):
        res, rows = self.export_rows(date_from="2026-11-01", date_to="2026-11-01")
        self.assertEqual(rows[0][:3], ["Name", "Phone", "Email"])
        self.assertEqual([r[0] for r in rows[1:]], ["Asha Rao"])
        self.assertIn("leads_2026-11-01_to_2026-11-01.csv", res.headers["content-disposition"])
        _, everything = self.export_rows()
        self.assertEqual(len(everything) - 1, 3)  # the other tenant's lead is never included

    def test_export_blocks_spreadsheet_formulas_but_keeps_phone_numbers(self):
        _, rows = self.export_rows()
        by_name = {r[0]: r for r in rows[1:]}
        self.assertIn("'=HYPERLINK(\"http://x\")", by_name)
        self.assertEqual(by_name["Late Oct"][1], "+919715270360")

    def test_export_applies_the_same_filters_as_the_list(self):
        _, rows = self.export_rows(channel="whatsapp", score="Warm")
        self.assertEqual([r[0] for r in rows[1:]], ["Asha Rao"])
        _, rows = self.export_rows(date_from="2026-12-01", date_to="2026-12-31")
        self.assertEqual(len(rows), 1)  # header only

    def test_export_needs_login(self):
        self.assertEqual(self.client.get("/api/leads/export").status_code, 401)


if __name__ == "__main__":
    unittest.main()
