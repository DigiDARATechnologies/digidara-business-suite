"""Team WhatsApp alerts: an instant one per lead, then a summary once the customer goes quiet.
Only ever for the configured tenant, each sent once."""
import os
import sys
import unittest
from datetime import datetime, timedelta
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
    "TEAM_ALERT_SUMMARY_TEMPLATE": "lead_summary_alert",
    "TEAM_ALERT_SUMMARY_DELAY_MINUTES": "5",
}


class _Base(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant = self._tenant("owner@example.com")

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


class TeamAlertTests(_Base):
    def setUp(self):
        super().setUp()
        self.lead = self._lead(self.tenant, name="Rahul", score="Hot")

    def _lead(self, tenant, **kwargs):
        agent = self.db.query(Agent).filter_by(tenant_id=tenant.id).one()
        conv = Conversation(tenant_id=tenant.id, agent_id=agent.id, visitor_id="v", channel="whatsapp")
        self.db.add(conv)
        self.db.flush()
        self.db.add(Message(conversation_id=conv.id, tenant_id=tenant.id, sender="visitor", text="need a website"))
        lead = Lead(tenant_id=tenant.id, conversation_id=conv.id, channel="whatsapp",
                    phone=kwargs.pop("phone", "919999999999"),
                    conversation_summary=kwargs.pop("summary", "Wants a website.\nBudget 50k"),
                    lead_score=kwargs.pop("score", None), **kwargs)
        self.db.add(lead)
        self.db.commit()
        return lead

    def _run(self, lead, env=ENV):
        with patch.dict(os.environ, env, clear=False), patch.object(team_alert, "send_whatsapp_template") as tmpl:
            return team_alert.notify_team_of_lead(self.db, lead), tmpl

    def test_sends_template_to_both_numbers_once(self):
        sent, tmpl = self._run(self.lead)
        self.assertTrue(sent)
        self.assertEqual([c.kwargs["to"] for c in tmpl.call_args_list], ["918438875547", "919500011945"])
        self.assertEqual(tmpl.call_args_list[0].kwargs["template_name"], "new_lead_alert")
        params = tmpl.call_args_list[0].kwargs["body_params"]
        self.assertEqual(params[:5], ["WhatsApp", "Rahul", "919999999999", "Not provided", "Hot"])
        self.assertNotIn("\n", params[5])
        sent_again, tmpl2 = self._run(self.lead)
        self.assertFalse(sent_again)
        tmpl2.assert_not_called()

    def test_other_tenants_are_never_alerted(self):
        other = self._lead(self._tenant("someone@else.com"), name="Eve")
        sent, tmpl = self._run(other)
        self.assertFalse(sent)
        tmpl.assert_not_called()

    def test_off_when_not_configured(self):
        sent, tmpl = self._run(self.lead, env={"TEAM_ALERT_NUMBERS": "", "TEAM_ALERT_TENANT_EMAIL": ""})
        self.assertFalse(sent)
        tmpl.assert_not_called()

    def test_failure_releases_the_claim_so_it_retries(self):
        with patch.dict(os.environ, ENV), patch.object(team_alert, "send_whatsapp_template", side_effect=RuntimeError("x")):
            self.assertFalse(team_alert.notify_team_of_lead(self.db, self.lead))
        self.db.refresh(self.lead)
        self.assertIsNone(self.lead.team_alert_sent_at)

    def test_a_phone_number_alone_is_enough(self):
        # e.g. a WhatsApp customer whose profile name was not usable: the team still gets the number at once.
        bare = self._lead(self.tenant, summary=None)
        sent, tmpl = self._run(bare)
        self.assertTrue(sent)
        self.assertEqual(tmpl.call_args_list[0].kwargs["body_params"][1:3], ["Not provided", "919999999999"])

    def test_nothing_known_yet_waits(self):
        empty = self._lead(self.tenant, phone=None, summary=None)
        sent, tmpl = self._run(empty)
        self.assertFalse(sent)
        tmpl.assert_not_called()

    def test_queue_sends_in_the_background_only_for_the_company(self):
        def run_now(target, args, **_kwargs):
            class _Now:
                def start(self):
                    target(*args)
            return _Now()

        other = self._lead(self._tenant("someone@else.com"), name="Eve")
        with patch.dict(os.environ, ENV), patch.object(team_alert, "send_whatsapp_template") as tmpl, \
                patch.object(team_alert.threading, "Thread", side_effect=run_now) as thread, \
                patch.object(team_alert, "SessionLocal", lambda: Session(self.engine)):
            self.assertFalse(team_alert.queue_team_alert(self.db, other))
            thread.assert_not_called()
            self.assertTrue(team_alert.queue_team_alert(self.db, self.lead))
        self.assertEqual(tmpl.call_count, 2)
        self.db.refresh(self.lead)
        self.assertIsNotNone(self.lead.team_alert_sent_at)


class TeamSummaryAlertTests(_Base):
    """The second alert: name, phone, channel and AI summary once the customer is quiet for 5 minutes."""

    def setUp(self):
        super().setUp()
        self.now = datetime(2026, 10, 23, 12, 0, 0)

    def _lead(self, tenant, visitor_messages=2, quiet_minutes=6, alerted=True, summary=None, summarized_at=0):
        agent = self.db.query(Agent).filter_by(tenant_id=tenant.id).one()
        conv = Conversation(tenant_id=tenant.id, agent_id=agent.id, visitor_id=f"v{visitor_messages}-{quiet_minutes}",
                            channel="whatsapp")
        self.db.add(conv)
        self.db.flush()
        last = self.now - timedelta(minutes=quiet_minutes)
        for i in range(visitor_messages):
            self.db.add(Message(conversation_id=conv.id, tenant_id=tenant.id, sender="visitor", text=f"message {i}",
                                created_at=last - timedelta(minutes=visitor_messages - 1 - i)))
        lead = Lead(tenant_id=tenant.id, conversation_id=conv.id, channel="whatsapp", name="Rahul",
                    phone="919999999999", conversation_summary=summary, summary_message_count=summarized_at,
                    team_alert_sent_at=self.now - timedelta(minutes=30) if alerted else None)
        self.db.add(lead)
        self.db.commit()
        return lead

    def _pass(self, env=ENV, send_error=None):
        with patch.dict(os.environ, env), \
                patch.object(team_alert, "send_whatsapp_template", side_effect=send_error) as tmpl, \
                patch("ai_engine.llm_summarize", return_value=("Wants a website, budget 50k.", None)) as summarize, \
                patch("lead_summary.has_credit", return_value=True), patch("lead_summary.record_usage"):
            sent = team_alert.send_due_summaries(self.db, now=self.now)
        return sent, tmpl, summarize

    def test_sends_summary_to_both_numbers_once_after_five_quiet_minutes(self):
        lead = self._lead(self.tenant)
        sent, tmpl, _ = self._pass()
        self.assertEqual(sent, 1)
        self.assertEqual([c.kwargs["to"] for c in tmpl.call_args_list], ["918438875547", "919500011945"])
        self.assertEqual(tmpl.call_args_list[0].kwargs["template_name"], "lead_summary_alert")
        self.assertEqual(tmpl.call_args_list[0].kwargs["body_params"],
                         ["Rahul", "919999999999", "WhatsApp", "Wants a website, budget 50k."])
        self.db.refresh(lead)
        self.assertIsNotNone(lead.team_summary_sent_at)
        sent_again, tmpl2, _ = self._pass()
        self.assertEqual(sent_again, 0)
        tmpl2.assert_not_called()

    def test_waits_while_the_customer_is_still_chatting(self):
        self._lead(self.tenant, quiet_minutes=2)
        sent, tmpl, _ = self._pass()
        self.assertEqual(sent, 0)
        tmpl.assert_not_called()

    def test_a_single_hi_is_not_summarised(self):
        self._lead(self.tenant, visitor_messages=1)
        self.assertEqual(self._pass()[0], 0)

    def test_old_conversations_are_left_alone(self):
        self._lead(self.tenant, quiet_minutes=60 * 25)
        self.assertEqual(self._pass()[0], 0)

    def test_needs_the_instant_alert_first(self):
        self._lead(self.tenant, alerted=False)
        self.assertEqual(self._pass()[0], 0)

    def test_other_tenants_are_never_summarised(self):
        self._lead(self._tenant("someone@else.com"))
        sent, tmpl, _ = self._pass()
        self.assertEqual(sent, 0)
        tmpl.assert_not_called()

    def test_up_to_date_summary_is_reused_without_an_ai_call(self):
        self._lead(self.tenant, summary="Existing summary.", summarized_at=2)
        sent, tmpl, summarize = self._pass()
        self.assertEqual(sent, 1)
        summarize.assert_not_called()
        self.assertEqual(tmpl.call_args_list[0].kwargs["body_params"][3], "Existing summary.")

    def test_failed_send_releases_the_claim_so_it_retries(self):
        lead = self._lead(self.tenant)
        self.assertEqual(self._pass(send_error=RuntimeError("not approved"))[0], 0)
        self.db.refresh(lead)
        self.assertIsNone(lead.team_summary_sent_at)
        # The summary was written on the first try, so the retry costs no second AI call.
        sent, _, summarize = self._pass()
        self.assertEqual(sent, 1)
        summarize.assert_not_called()

    def test_off_when_summary_template_is_empty(self):
        self._lead(self.tenant)
        sent, tmpl, _ = self._pass(env={**ENV, "TEAM_ALERT_SUMMARY_TEMPLATE": ""})
        self.assertEqual(sent, 0)
        tmpl.assert_not_called()


if __name__ == "__main__":
    unittest.main()
