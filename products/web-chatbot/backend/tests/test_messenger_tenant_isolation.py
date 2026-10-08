import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


from crypto_utils import encrypt_token
from fakes import completion
from database import Base
from models import Agent, Conversation, Lead, MessengerConnection, Message, Tenant
from routers.messenger import _process_and_reply as _process_webhook_payload


class MessengerTenantIsolationTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)

    def test_two_pages_route_only_to_their_own_tenants(self):
        with Session(self.engine) as db:
            tenant_a = Tenant(name="Tenant A")
            tenant_b = Tenant(name="Tenant B")
            db.add_all([tenant_a, tenant_b])
            db.flush()
            agent_a = Agent(tenant_id=tenant_a.id, name="Agent A", channel="messenger", tone="helpful")
            agent_b = Agent(tenant_id=tenant_b.id, name="Agent B", channel="messenger", tone="helpful")
            db.add_all([agent_a, agent_b])
            db.flush()
            db.add_all([
                MessengerConnection(tenant_id=tenant_a.id, agent_id=agent_a.id, page_id="page-a", page_access_token=encrypt_token("token-a"), page_name="Page A"),
                MessengerConnection(tenant_id=tenant_b.id, agent_id=agent_b.id, page_id="page-b", page_access_token=encrypt_token("token-b"), page_name="Page B"),
            ])
            db.commit()

            with patch("routers.messenger.send_messenger_text") as send, patch("ai_engine.llm_complete", return_value=completion("hello there", tokens=(1, 1))):
                _process_webhook_payload({"entry": [{"id": "page-a", "messaging": [{"sender": {"id": "visitor-a"}, "message": {"text": "agent"}}]}]}, db)
                _process_webhook_payload({"entry": [{"id": "page-b", "messaging": [{"sender": {"id": "visitor-b"}, "message": {"text": "agent"}}]}]}, db)

            conversations = list(db.scalars(select(Conversation).order_by(Conversation.visitor_id)))
            self.assertEqual(
                [(row.visitor_id, row.tenant_id, row.agent_id, row.channel) for row in conversations],
                [("visitor-a", tenant_a.id, agent_a.id, "messenger"), ("visitor-b", tenant_b.id, agent_b.id, "messenger")],
            )
            leads = list(db.scalars(select(Lead).order_by(Lead.tenant_id)))
            self.assertEqual({(lead.tenant_id, lead.channel, lead.stage) for lead in leads}, {
                (tenant_a.id, "messenger", "New"), (tenant_b.id, "messenger", "New")
            })
            messages = list(db.scalars(select(Message)))
            self.assertTrue(all(message.tenant_id in {tenant_a.id, tenant_b.id} for message in messages))
            self.assertEqual(send.call_count, 2)
            self.assertEqual({call.kwargs["page_access_token"] for call in send.call_args_list}, {"token-a", "token-b"})


if __name__ == "__main__":
    unittest.main()
