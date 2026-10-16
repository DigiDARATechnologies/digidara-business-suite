"""Customers who connect a token from their OWN Meta app: webhooks signed with their app secret."""
import hashlib
import hmac
import json
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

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


import routers.whatsapp as whatsapp_module
import whatsapp_client
from crypto_utils import encrypt_token
from database import Base
from models import Agent, Tenant, WhatsAppConnection
from routers.whatsapp import _verify_own_app_signature

OWN_SECRET = "customer-own-app-secret"


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def payload_for(*phone_ids: str) -> bytes:
    return json.dumps({"entry": [{"changes": [{"value": {"metadata": {"phone_number_id": p}, "messages": []}} for p in phone_ids]}]}).encode()


class OwnAppSignatureTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(create_engine("sqlite://"))
        Base.metadata.create_all(self.db.get_bind())
        for phone, secret in (("phone-own", OWN_SECRET), ("phone-plain", None)):
            tenant = Tenant(name=phone)  # one WhatsApp agent per tenant
            self.db.add(tenant)
            self.db.flush()
            agent = Agent(tenant_id=tenant.id, name=phone, channel="whatsapp", tone="friendly")
            self.db.add(agent)
            self.db.flush()
            self.db.add(WhatsAppConnection(
                tenant_id=tenant.id, agent_id=agent.id, phone_number_id=phone, waba_id="w",
                access_token=encrypt_token("tok"), app_secret=encrypt_token(secret) if secret else None,
            ))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_a_call_signed_with_the_customers_own_app_secret_is_accepted(self):
        body = payload_for("phone-own")
        self.assertTrue(_verify_own_app_signature(self.db, body, sign(OWN_SECRET, body)))

    def test_a_wrong_secret_is_rejected(self):
        body = payload_for("phone-own")
        self.assertFalse(_verify_own_app_signature(self.db, body, sign("someone-else", body)))

    def test_a_number_without_its_own_secret_never_passes(self):
        body = payload_for("phone-plain")
        self.assertFalse(_verify_own_app_signature(self.db, body, sign(OWN_SECRET, body)))

    def test_a_secret_cannot_authorise_events_for_another_number(self):
        body = payload_for("phone-own", "phone-plain")
        self.assertFalse(_verify_own_app_signature(self.db, body, sign(OWN_SECRET, body)))

    def test_missing_malformed_or_unknown_input_is_rejected(self):
        body = payload_for("phone-own")
        self.assertFalse(_verify_own_app_signature(self.db, body, None))
        self.assertFalse(_verify_own_app_signature(self.db, body, "sha256=bad"))
        self.assertFalse(_verify_own_app_signature(self.db, b"not json", sign(OWN_SECRET, b"not json")))
        unknown = payload_for("phone-nobody")
        self.assertFalse(_verify_own_app_signature(self.db, unknown, sign(OWN_SECRET, unknown)))


class SubscribeTests(unittest.TestCase):
    def test_default_subscribe_swallows_a_refusal(self):
        with patch("whatsapp_client.httpx.post", return_value=MagicMock(status_code=400, text="nope")) as post:
            whatsapp_client.subscribe_app_to_waba("waba", "tok")  # must not raise
        self.assertIsNone(post.call_args.kwargs["json"])

    def test_override_sends_our_url_and_verify_token(self):
        with patch("whatsapp_client.httpx.post", return_value=MagicMock(status_code=200, text="{}")) as post:
            whatsapp_client.subscribe_app_to_waba("waba", "tok", override_callback_uri="https://x/webhooks/whatsapp", verify_token="vt")
        self.assertEqual({"override_callback_uri": "https://x/webhooks/whatsapp", "verify_token": "vt"}, post.call_args.kwargs["json"])

    def test_override_refusal_raises_so_the_customer_sees_it(self):
        with patch("whatsapp_client.httpx.post", return_value=MagicMock(status_code=403, text="no permission")):
            with self.assertRaises(whatsapp_client.WhatsAppAPIError):
                whatsapp_client.subscribe_app_to_waba("waba", "tok", override_callback_uri="https://x", verify_token="vt")


if __name__ == "__main__":
    unittest.main()
