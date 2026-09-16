"""Tests for the authenticated CRM-credentials settings API
(GET/PUT/DELETE /api/crm-credentials), calling the router functions
directly the same way test_sync_crm_service_key.py does."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


from auth import AuthenticatedUser
from database import Base
from models import Tenant
from routers.crm_credentials import delete_credential, get_status, update_credential
from schemas import CrmCredentialUpdate

_SAFE_PUBLIC_ADDRINFO = [(2, 1, 6, "", ("8.8.8.8", 443))]


class CrmCredentialsRouterTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant_a = Tenant(name="Tenant A")
        self.tenant_b = Tenant(name="Tenant B")
        self.db.add_all([self.tenant_a, self.tenant_b])
        self.db.commit()
        self.user_a = AuthenticatedUser(user_id="u-a", tenant_id=self.tenant_a.id, email="a@example.com", role="owner")
        self.user_b = AuthenticatedUser(user_id="u-b", tenant_id=self.tenant_b.id, email="b@example.com", role="owner")

    def tearDown(self):
        self.db.close()

    def test_get_status_for_unconfigured_tenant(self):
        result = get_status(db=self.db, user=self.user_a)
        self.assertEqual({"configured": False, "last_four": None, "rotated_at": None}, result)

    @patch("crm_credentials_service.socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_update_then_get_reflects_masked_status_only(self, _dns):
        body = CrmCredentialUpdate(
            endpoint="https://crm.example.com/webhook", api_key="abcd1234", signing_secret="topsecret",
        )
        result = update_credential(body, db=self.db, user=self.user_a)
        self.assertTrue(result["configured"])
        self.assertEqual("1234", result["last_four"])
        serialized = str(result)
        self.assertNotIn("abcd1234", serialized)
        self.assertNotIn("topsecret", serialized)
        self.assertNotIn("https://crm.example.com/webhook", serialized)

        fetched = get_status(db=self.db, user=self.user_a)
        self.assertEqual(result, fetched)

    def test_update_rejects_all_blank_fields(self):
        with self.assertRaises(HTTPException) as ctx:
            update_credential(CrmCredentialUpdate(), db=self.db, user=self.user_a)
        self.assertEqual(422, ctx.exception.status_code)

    def test_update_rejects_unsafe_endpoint(self):
        with self.assertRaises(HTTPException) as ctx:
            update_credential(
                CrmCredentialUpdate(endpoint="http://not-https.example.com/webhook"),
                db=self.db, user=self.user_a,
            )
        self.assertEqual(422, ctx.exception.status_code)

    @patch("crm_credentials_service.socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_tenant_b_cannot_see_tenant_as_configured_credential(self, _dns):
        update_credential(
            CrmCredentialUpdate(endpoint="https://a.example.com/webhook", api_key="tenant-a-key", signing_secret="s"),
            db=self.db, user=self.user_a,
        )
        result_b = get_status(db=self.db, user=self.user_b)
        self.assertEqual({"configured": False, "last_four": None, "rotated_at": None}, result_b)

    @patch("crm_credentials_service.socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_delete_only_removes_the_calling_tenants_credential(self, _dns):
        update_credential(
            CrmCredentialUpdate(endpoint="https://a.example.com/webhook", api_key="a-key", signing_secret="s"),
            db=self.db, user=self.user_a,
        )
        update_credential(
            CrmCredentialUpdate(endpoint="https://b.example.com/webhook", api_key="b-key", signing_secret="s"),
            db=self.db, user=self.user_b,
        )
        delete_credential(db=self.db, user=self.user_a)
        self.assertFalse(get_status(db=self.db, user=self.user_a)["configured"])
        self.assertTrue(get_status(db=self.db, user=self.user_b)["configured"])


if __name__ == "__main__":
    unittest.main()
