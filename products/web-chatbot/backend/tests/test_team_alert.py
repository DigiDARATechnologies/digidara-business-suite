"""The team WhatsApp alert: only for the configured tenant, once per lead, template + transcript."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


import team_alert
from crypto_utils import encrypt_token
from database import Base
from models import Agent, Conversation, Lead, Message, Tenant, User, WhatsAppConnection

ENV = {
    "TEAM_ALERT_TENANT_EMAIL": "Owner@Example.com",
    "TEAM_ALERT_NUMBERS": "+91 84388 75547, 919500011945",
    "TEAM_ALERT_TEMPLATE": "new_lead_alert",
}


class TeamAlertTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant = self._tenant("owner@example.com")
        self.lead = self._lead(self.tenant, name="Rahul", score="Hot")

    def tearDown(self):
        self.db.close()

    def _tenant(self, email):
        tenant = Tenant(name=email)
        self.db.add(tenant)
        self.db.flush()
        self.db.add(User(tenant_id=tenant.id, email=email, password_hash="x", role="owner"))
        agent = Agent(tenant_id=tenant.id, name="bot", channel="whatsapp", tone="helpful")
        self.db.add(agent)
        self.db.flush()
        self.db.add(WhatsAppConnection(tenant_id=tenant.id, agent_id=agent.id, phone_number_id=f"pn-{email}",
                                       waba_id="w", access_token=encrypt_token("tok")))
        self.db.commit()
        return tenant

    def _lead(self, tenant, **kwargs):
        agent = self.db.query(Agent).filter_by(tenant_id=tenant.id).one()
        conv = Conversation(tenant_id=tenant.id, agent_id=agent.id, visitor_id="v", channel="whatsapp")
        self.db.add(conv)
        self.db.flush()
        self.db.add(Message(conversation_id=conv.id, tenant_id=tenant.id, sender="visitor", text="need a website"))
        lead = Lead(tenant_id=tenant.id, conversation_id=conv.id, channel="whatsapp", phone="919999999999",
                    conversation_summary="Wants a website.\nBudget 50k", lead_score=kwargs.pop("score", None), **kwargs)
        self.db.add(lead)
        self.db.commit()
        return lead

    def _run(self, lead, env=ENV):
        with patch.dict(os.environ, env, clear=False), \
                patch.object(team_alert, "send_whatsapp_template") as tmpl, \
                patch.object(team_alert, "send_whatsapp_text") as text:
            return team_alert.notify_team_of_lead(self.db, lead), tmpl, text

    def test_sends_template_and_transcript_to_both_numbers_once(self):
        sent, tmpl, text = self._run(self.lead)
        self.assertTrue(sent)
        self.assertEqual([c.kwargs["to"] for c in tmpl.call_args_list], ["918438875547", "919500011945"])
        params = tmpl.call_args_list[0].kwargs["body_params"]
        self.assertEqual(params[:5], ["WhatsApp", "Rahul", "919999999999", "Not provided", "Hot"])
        self.assertNotIn("\n", params[5])
        self.assertIn("need a website", text.call_args.kwargs["text"])
        sent_again, tmpl2, _ = self._run(self.lead)
        self.assertFalse(sent_again)
        tmpl2.assert_not_called()

    def test_other_tenants_are_never_alerted(self):
        other = self._lead(self._tenant("someone@else.com"), name="Eve")
        sent, tmpl, _ = self._run(other)
        self.assertFalse(sent)
        tmpl.assert_not_called()

    def test_off_when_not_configured(self):
        sent, tmpl, _ = self._run(self.lead, env={"TEAM_ALERT_NUMBERS": "", "TEAM_ALERT_TENANT_EMAIL": ""})
        self.assertFalse(sent)
        tmpl.assert_not_called()

    def test_failure_releases_the_claim_so_it_retries(self):
        with patch.dict(os.environ, ENV), patch.object(team_alert, "send_whatsapp_template", side_effect=RuntimeError("x")):
            self.assertFalse(team_alert.notify_team_of_lead(self.db, self.lead))
        self.db.refresh(self.lead)
        self.assertIsNone(self.lead.team_alert_sent_at)

    def test_waits_until_something_beyond_the_phone_is_captured(self):
        bare = self._lead(self._tenant("owner2@example.com"))
        self.assertFalse(team_alert.notify_team_of_lead(self.db, bare))


if __name__ == "__main__":
    unittest.main()
