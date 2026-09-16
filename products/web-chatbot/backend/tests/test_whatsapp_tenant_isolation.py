import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
# Keep this test independent from the placeholder key loaded from backend/.env
# by the application modules during test collection.
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


from ai_client import ChatReply, ChatUsage
from crypto_utils import encrypt_token
from database import Base
from models import Agent, Conversation, Lead, Message, Tenant, WhatsAppConnection
from routers.whatsapp import _process_webhook_payload

_FAKE_REPLY = ChatReply(text="agent reply", usage=ChatUsage(input_tokens=1, output_tokens=1))


class WhatsAppTenantIsolationTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)

    def test_two_numbers_route_only_to_their_own_tenants(self):
        with Session(self.engine) as db:
            tenant_a = Tenant(name="Tenant A")
            tenant_b = Tenant(name="Tenant B")
            db.add_all([tenant_a, tenant_b])
            db.flush()
            agent_a = Agent(tenant_id=tenant_a.id, name="Agent A", channel="whatsapp", tone="helpful")
            agent_b = Agent(tenant_id=tenant_b.id, name="Agent B", channel="whatsapp", tone="helpful")
            db.add_all([agent_a, agent_b])
            db.flush()
            db.add_all([
                WhatsAppConnection(
                    tenant_id=tenant_a.id, agent_id=agent_a.id, phone_number_id="phone-a", waba_id="waba-a",
                    access_token=encrypt_token("token-a"), display_phone_number="+1-a",
                ),
                WhatsAppConnection(
                    tenant_id=tenant_b.id, agent_id=agent_b.id, phone_number_id="phone-b", waba_id="waba-b",
                    access_token=encrypt_token("token-b"), display_phone_number="+1-b",
                ),
            ])
            db.commit()

            def _webhook(phone_number_id: str, visitor: str) -> dict:
                return {
                    "entry": [{
                        "changes": [{
                            "value": {
                                "metadata": {"phone_number_id": phone_number_id},
                                "messages": [{"from": visitor, "type": "text", "text": {"body": "agent"}}],
                            }
                        }]
                    }]
                }

            with patch("routers.whatsapp.send_whatsapp_text") as send, \
                    patch("routers.whatsapp.generate_reply", return_value=_FAKE_REPLY):
                _process_webhook_payload(_webhook("phone-a", "visitor-a"), db)
                _process_webhook_payload(_webhook("phone-b", "visitor-b"), db)

            conversations = list(db.scalars(select(Conversation).order_by(Conversation.visitor_id)))
            self.assertEqual(
                [(row.visitor_id, row.tenant_id, row.agent_id, row.channel) for row in conversations],
                [("visitor-a", tenant_a.id, agent_a.id, "whatsapp"), ("visitor-b", tenant_b.id, agent_b.id, "whatsapp")],
            )
            leads = list(db.scalars(select(Lead).order_by(Lead.tenant_id)))
            self.assertEqual({(lead.tenant_id, lead.channel, lead.stage) for lead in leads}, {
                (tenant_a.id, "whatsapp", "New"), (tenant_b.id, "whatsapp", "New")
            })
            messages = list(db.scalars(select(Message)))
            self.assertTrue(all(message.tenant_id in {tenant_a.id, tenant_b.id} for message in messages))
            self.assertEqual(send.call_count, 2)
            self.assertEqual({call.kwargs["access_token"] for call in send.call_args_list}, {"token-a", "token-b"})
            self.assertEqual({call.kwargs["phone_number_id"] for call in send.call_args_list}, {"phone-a", "phone-b"})

    def test_unknown_phone_number_id_is_ignored_without_leaking_to_any_tenant(self):
        with Session(self.engine) as db:
            tenant_a = Tenant(name="Tenant A")
            db.add(tenant_a)
            db.flush()
            agent_a = Agent(tenant_id=tenant_a.id, name="Agent A", channel="whatsapp", tone="helpful")
            db.add(agent_a)
            db.flush()
            db.add(WhatsAppConnection(
                tenant_id=tenant_a.id, agent_id=agent_a.id, phone_number_id="phone-a", waba_id="waba-a",
                access_token=encrypt_token("token-a"), display_phone_number="+1-a",
            ))
            db.commit()

            payload = {
                "entry": [{
                    "changes": [{
                        "value": {
                            "metadata": {"phone_number_id": "phone-unknown"},
                            "messages": [{"from": "visitor-x", "type": "text", "text": {"body": "hi"}}],
                        }
                    }]
                }]
            }

            with patch("routers.whatsapp.send_whatsapp_text") as send:
                _process_webhook_payload(payload, db)

            self.assertEqual(list(db.scalars(select(Conversation))), [])
            self.assertEqual(list(db.scalars(select(Lead))), [])
            send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
