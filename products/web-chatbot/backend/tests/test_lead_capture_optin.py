"""Lead capture is opt-in: no saved fields = the assistant just answers and nothing lands in Leads;
saved required fields on the website = the details form must be filled before the chat opens."""
import os
import sys
import unittest
import uuid
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

import ai_engine
from fakes import LEAD_FIELDS, completion, fake_llm
from main import app
from models import Conversation, Lead
from prompt_builder import VisitorProfile
from rate_limit import auth_limiter, chat_limiter, leads_limiter
from test_ai_engine import SAVE_LEAD, EngineBase

REQUIRED_FIELDS = [
    {"key": "name", "label": "Name", "type": "text", "mode": "required"},
    {"key": "phone", "label": "Phone", "type": "phone", "mode": "required"},
]


class CaptureOffEngineTests(EngineBase):
    """The base agent has lead fields; these tests switch capture off."""

    def setUp(self):
        super().setUp()
        self.agent.lead_capture_fields = None
        self.db.commit()

    def leads(self):
        return list(self.db.scalars(select(Lead)))

    def test_plain_chat_creates_no_lead_and_never_offers_save_lead(self):
        conv = self.conversation()
        with fake_llm(completion("Happy to help!")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "what are your hours?", "website")
        self.assertEqual(reply.text, "Happy to help!")
        self.assertEqual(self.leads(), [])
        offered = [t["function"]["name"] for t in (llm.call_args.args[1] or [])]
        self.assertNotIn("save_lead", offered)
        self.assertIn("request_human_agent", offered)
        system_prompt = llm.call_args.args[0][0]["content"]
        self.assertNotIn("LEAD DETAILS", system_prompt)
        self.assertNotIn("save_lead", system_prompt)
        self.assertIn("Do not ask for the visitor's name", system_prompt)

    def test_a_save_lead_call_is_refused_and_creates_nothing(self):
        conv = self.conversation()
        with fake_llm(completion("", tool_calls=[SAVE_LEAD]), completion("ok")):
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "I am Arjun, 98765 11111", "website")
        self.assertFalse(reply.tool_calls[0]["result"]["ok"])
        self.assertEqual(self.leads(), [])

    def test_whatsapp_without_capture_does_not_store_the_senders_number_as_a_lead(self):
        self.agent.channel = "whatsapp"
        self.db.commit()
        conv = self.conversation(channel="whatsapp", visitor="919800000000")
        with fake_llm(completion("Hello!")):
            ai_engine.generate_agent_reply(
                self.db, self.agent, conv, "hi", "whatsapp", VisitorProfile(name="Meera", phone="919800000000")
            )
        self.assertEqual(self.leads(), [])

    def test_handoff_still_flags_emails_and_pauses_the_ai_without_creating_a_lead(self):
        self.agent.channel = "instagram"
        self.db.commit()
        conv = self.conversation(channel="instagram", visitor="ig-1")
        with fake_llm(completion("", tool_calls=[("request_human_agent", {"reason": "wants a person"})]), completion("Our team will help you.")):
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "I want a human", "instagram")
        self.assertTrue(reply.tool_calls[0]["result"]["flagged"])
        self.assertTrue(reply.tool_calls[0]["result"]["ai_paused"])
        self.db.refresh(conv)
        self.assertIsNotNone(conv.handoff_requested_at)
        self.assertTrue(conv.human_mode)  # the pause no longer depends on a lead row
        self.assertEqual(self.leads(), [])
        with fake_llm(completion("should stay quiet")) as llm:
            again = ai_engine.generate_agent_reply(self.db, self.agent, conv, "hello?", "instagram")
        llm.assert_not_called()
        self.assertIsNone(again.text)

    def test_hidden_only_fields_also_mean_capture_is_off(self):
        self.agent.lead_capture_fields = [{"key": "name", "label": "Name", "type": "text", "mode": "hidden"}]
        self.db.commit()
        with fake_llm(completion("hi")):
            ai_engine.generate_agent_reply(self.db, self.agent, self.conversation(), "hello", "website")
        self.assertEqual(self.leads(), [])


class CaptureApiTests(unittest.TestCase):
    def setUp(self):
        for limiter in (auth_limiter, chat_limiter, leads_limiter):
            limiter._buckets.clear()
        self.client = TestClient(app)
        email = f"optin-{uuid.uuid4().hex}@example.com"
        res = self.client.post("/api/auth/signup", json={"business_name": "OptIn Co", "email": email, "password": "Passw0rd!x"})
        self.headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
        self.widget_key = self.client.get("/api/auth/tenant", headers=self.headers).json()["widget_key"]
        self.origin = {"Origin": "http://localhost"}

    def make_agent(self, fields):
        body = {"name": "Bot", "channel": "website", "tone": "Friendly"}
        if fields is not None:
            body["lead_capture_fields"] = fields
        res = self.client.post("/api/agents", json=body, headers=self.headers)
        self.assertEqual(res.status_code, 201)
        return res.json()["id"]

    def chat(self, agent_id, visitor):
        with fake_llm(completion("Sure!")):
            return self.client.post(
                "/api/chat",
                json={"agent_id": agent_id, "widget_key": self.widget_key, "visitor_id": visitor, "message": "hi"},
                headers=self.origin,
            )

    def capture(self, agent_id, visitor, answers):
        return self.client.post(
            "/api/leads/capture",
            json={"agent_id": agent_id, "widget_key": self.widget_key, "visitor_id": visitor, "answers": answers},
            headers=self.origin,
        )

    def config(self, agent_id):
        return self.client.get(f"/api/widget/{agent_id}/config?key={self.widget_key}", headers=self.origin).json()

    def test_nothing_configured_chat_works_and_widget_shows_no_form(self):
        agent_id = self.make_agent(None)
        cfg = self.config(agent_id)
        self.assertEqual((cfg["lead_capture_enabled"], cfg["lead_capture_required"], cfg["lead_capture_fields"]), (False, False, []))
        self.assertEqual(self.chat(agent_id, "v1").status_code, 200)
        self.assertEqual(self.client.get("/api/leads", headers=self.headers).json(), [])

    def test_capture_endpoint_refuses_when_capture_is_off(self):
        agent_id = self.make_agent(None)
        res = self.capture(agent_id, "v1", {"name": "Ada"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get("/api/leads", headers=self.headers).json(), [])

    def test_required_fields_gate_the_chat_until_the_form_is_submitted(self):
        agent_id = self.make_agent(REQUIRED_FIELDS)
        cfg = self.config(agent_id)
        self.assertTrue(cfg["lead_capture_enabled"])
        self.assertTrue(cfg["lead_capture_required"])
        self.assertEqual([f["key"] for f in cfg["lead_capture_fields"]], ["name", "phone"])

        blocked = self.chat(agent_id, "v1")
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()["detail"], "lead_required")

        bad = self.capture(agent_id, "v1", {"name": "Ada", "phone": "12345"})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(self.chat(agent_id, "v1").status_code, 403)  # a failed form does not unlock the chat

        ok = self.capture(agent_id, "v1", {"name": "Ada Rao", "phone": "98765 43210"})
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(self.chat(agent_id, "v1").status_code, 200)
        self.assertEqual(self.chat(agent_id, "someone-else").status_code, 403)  # per visitor

        leads = self.client.get("/api/leads", headers=self.headers).json()
        self.assertEqual([(l["name"], l["phone"]) for l in leads], [("Ada Rao", "+919876543210")])

    def test_optional_only_fields_show_a_form_but_never_block_the_chat(self):
        agent_id = self.make_agent(LEAD_FIELDS)
        cfg = self.config(agent_id)
        self.assertTrue(cfg["lead_capture_enabled"])
        self.assertFalse(cfg["lead_capture_required"])
        self.assertEqual(self.chat(agent_id, "v1").status_code, 200)

    def test_hidden_fields_are_not_sent_to_the_widget(self):
        agent_id = self.make_agent([
            {"key": "name", "label": "Name", "type": "text", "mode": "required"},
            {"key": "secret", "label": "Secret", "type": "text", "mode": "hidden"},
        ])
        self.assertEqual([f["key"] for f in self.config(agent_id)["lead_capture_fields"]], ["name"])

    def test_saving_an_empty_field_list_turns_capture_off_again(self):
        agent_id = self.make_agent(REQUIRED_FIELDS)
        res = self.client.patch(f"/api/agents/{agent_id}", json={"lead_capture_fields": []}, headers=self.headers)
        self.assertEqual(res.status_code, 200)
        self.assertIsNone(res.json()["lead_capture_fields"])
        self.assertFalse(self.config(agent_id)["lead_capture_enabled"])
        self.assertEqual(self.chat(agent_id, "v1").status_code, 200)


if __name__ == "__main__":
    unittest.main()
