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


from crypto_utils import encrypt_token
from database import Base
from models import Agent, Conversation, InstagramConnection, Lead, Message, Tenant
from routers.instagram import _process_webhook_payload


class InstagramTenantIsolationTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)

    def test_two_ig_accounts_route_only_to_their_own_tenants(self):
        with Session(self.engine) as db:
            tenant_a = Tenant(name="Tenant A")
            tenant_b = Tenant(name="Tenant B")
            db.add_all([tenant_a, tenant_b])
            db.flush()
            agent_a = Agent(tenant_id=tenant_a.id, name="Agent A", channel="instagram", tone="helpful")
            agent_b = Agent(tenant_id=tenant_b.id, name="Agent B", channel="instagram", tone="helpful")
            db.add_all([agent_a, agent_b])
            db.flush()
            db.add_all([
                InstagramConnection(
                    tenant_id=tenant_a.id, agent_id=agent_a.id, ig_account_id="ig-a", page_id="page-a",
                    access_token=encrypt_token("token-a"), ig_username="brand_a",
                ),
                InstagramConnection(
                    tenant_id=tenant_b.id, agent_id=agent_b.id, ig_account_id="ig-b", page_id="page-b",
                    access_token=encrypt_token("token-b"), ig_username="brand_b",
                ),
            ])
            db.commit()

            with patch("routers.instagram.send_instagram_text") as send:
                _process_webhook_payload({"entry": [{"id": "ig-a", "messaging": [{"sender": {"id": "visitor-a"}, "message": {"text": "agent"}}]}]}, db)
                _process_webhook_payload({"entry": [{"id": "ig-b", "messaging": [{"sender": {"id": "visitor-b"}, "message": {"text": "agent"}}]}]}, db)

            conversations = list(db.scalars(select(Conversation).order_by(Conversation.visitor_id)))
            self.assertEqual(
                [(row.visitor_id, row.tenant_id, row.agent_id, row.channel) for row in conversations],
                [("visitor-a", tenant_a.id, agent_a.id, "instagram"), ("visitor-b", tenant_b.id, agent_b.id, "instagram")],
            )
            leads = list(db.scalars(select(Lead).order_by(Lead.tenant_id)))
            self.assertEqual({(lead.tenant_id, lead.channel, lead.stage) for lead in leads}, {
                (tenant_a.id, "instagram", "Contacted"), (tenant_b.id, "instagram", "Contacted")
            })
            messages = list(db.scalars(select(Message)))
            self.assertTrue(all(message.tenant_id in {tenant_a.id, tenant_b.id} for message in messages))
            self.assertEqual(send.call_count, 2)
            self.assertEqual({call.kwargs["page_access_token"] for call in send.call_args_list}, {"token-a", "token-b"})
            self.assertEqual({call.kwargs["ig_account_id"] for call in send.call_args_list}, {"ig-a", "ig-b"})

    def test_unknown_ig_account_is_ignored_without_leaking_to_any_tenant(self):
        with Session(self.engine) as db:
            tenant_a = Tenant(name="Tenant A")
            db.add(tenant_a)
            db.flush()
            agent_a = Agent(tenant_id=tenant_a.id, name="Agent A", channel="instagram", tone="helpful")
            db.add(agent_a)
            db.flush()
            db.add(InstagramConnection(
                tenant_id=tenant_a.id, agent_id=agent_a.id, ig_account_id="ig-a", page_id="page-a",
                access_token=encrypt_token("token-a"), ig_username="brand_a",
            ))
            db.commit()

            with patch("routers.instagram.send_instagram_text") as send:
                _process_webhook_payload({"entry": [{"id": "ig-unknown", "messaging": [{"sender": {"id": "visitor-x"}, "message": {"text": "hi"}}]}]}, db)

            self.assertEqual(list(db.scalars(select(Conversation))), [])
            self.assertEqual(list(db.scalars(select(Lead))), [])
            send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
