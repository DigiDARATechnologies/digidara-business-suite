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


from ai_client import ChatReply, ChatUsage
from crypto_utils import encrypt_token
from database import Base
from models import (
    Agent, InstagramConnection, Lead, Message, MessengerConnection, Tenant, TokenUsage, WhatsAppConnection,
)
from routers.instagram import _process_webhook_payload as instagram_process_webhook_payload
from routers.messenger import _process_webhook_payload as messenger_process_webhook_payload
from routers.whatsapp import _process_webhook_payload as whatsapp_process_webhook_payload

_FAKE_REPLY = ChatReply(text="agent reply", usage=ChatUsage(input_tokens=1, output_tokens=1))


class WebhookIdempotencyTest(unittest.TestCase):
    """A Meta webhook redelivery of the same provider message id must be a
    no-op: no second Message/TokenUsage row and no second outbound send --
    see 'Meta webhook retries are processed repeatedly' on the bug board."""

    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)

    def test_duplicate_whatsapp_delivery_is_ignored(self):
        with Session(self.engine) as db:
            tenant = Tenant(name="Tenant A")
            db.add(tenant)
            db.flush()
            agent = Agent(tenant_id=tenant.id, name="Agent A", channel="whatsapp", tone="helpful")
            db.add(agent)
            db.flush()
            db.add(WhatsAppConnection(
                tenant_id=tenant.id, agent_id=agent.id, phone_number_id="phone-a", waba_id="waba-a",
                access_token=encrypt_token("token-a"), display_phone_number="+1-a",
            ))
            db.commit()

            payload = {
                "entry": [{
                    "changes": [{
                        "value": {
                            "metadata": {"phone_number_id": "phone-a"},
                            "messages": [{
                                "id": "wamid.SAME-EVENT",
                                "from": "visitor-a",
                                "type": "text",
                                "text": {"body": "hi"},
                            }],
                        }
                    }]
                }]
            }

            with patch("routers.whatsapp.send_whatsapp_text") as send, \
                    patch("routers.whatsapp.generate_reply", return_value=_FAKE_REPLY):
                whatsapp_process_webhook_payload(payload, db)
                whatsapp_process_webhook_payload(payload, db)  # Meta redelivery

            self.assertEqual(send.call_count, 1)
            self.assertEqual(len(list(db.scalars(select(Message)))), 2)  # 1 visitor + 1 agent, not 4
            self.assertEqual(len(list(db.scalars(select(TokenUsage)))), 1)
            self.assertEqual(len(list(db.scalars(select(Lead)))), 1)

    def test_duplicate_messenger_delivery_is_ignored(self):
        with Session(self.engine) as db:
            tenant = Tenant(name="Tenant A")
            db.add(tenant)
            db.flush()
            agent = Agent(tenant_id=tenant.id, name="Agent A", channel="messenger", tone="helpful")
            db.add(agent)
            db.flush()
            db.add(MessengerConnection(
                tenant_id=tenant.id, agent_id=agent.id, page_id="page-a", page_access_token=encrypt_token("token-a"),
            ))
            db.commit()

            payload = {
                "entry": [{
                    "id": "page-a",
                    "messaging": [{
                        "sender": {"id": "visitor-a"},
                        "message": {"mid": "mid.SAME-EVENT", "text": "hi"},
                    }],
                }]
            }

            with patch("routers.messenger.send_messenger_text") as send, \
                    patch("routers.messenger.generate_reply", return_value=_FAKE_REPLY):
                messenger_process_webhook_payload(payload, db)
                messenger_process_webhook_payload(payload, db)  # Meta redelivery

            self.assertEqual(send.call_count, 1)
            self.assertEqual(len(list(db.scalars(select(Message)))), 2)
            self.assertEqual(len(list(db.scalars(select(TokenUsage)))), 1)

    def test_duplicate_instagram_delivery_is_ignored(self):
        with Session(self.engine) as db:
            tenant = Tenant(name="Tenant A")
            db.add(tenant)
            db.flush()
            agent = Agent(tenant_id=tenant.id, name="Agent A", channel="instagram", tone="helpful")
            db.add(agent)
            db.flush()
            db.add(InstagramConnection(
                tenant_id=tenant.id, agent_id=agent.id, ig_account_id="ig-a", access_token=encrypt_token("token-a"),
            ))
            db.commit()

            payload = {
                "entry": [{
                    "id": "ig-a",
                    "messaging": [{
                        "sender": {"id": "visitor-a"},
                        "message": {"mid": "mid.SAME-EVENT", "text": "hi"},
                    }],
                }]
            }

            with patch("routers.instagram.send_instagram_text") as send, \
                    patch("routers.instagram.generate_reply", return_value=_FAKE_REPLY):
                instagram_process_webhook_payload(payload, db)
                instagram_process_webhook_payload(payload, db)  # Meta redelivery

            self.assertEqual(send.call_count, 1)
            self.assertEqual(len(list(db.scalars(select(Message)))), 2)
            self.assertEqual(len(list(db.scalars(select(TokenUsage)))), 1)


if __name__ == "__main__":
    unittest.main()
