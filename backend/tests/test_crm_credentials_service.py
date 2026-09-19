import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import socket

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


import crm_credentials_service as creds
from database import Base
from models import CrmCredential, Tenant

_SAFE_PUBLIC_ADDRINFO = [(2, 1, 6, "", ("8.8.8.8", 443))]


class ValidateSafeHttpsEndpointTests(unittest.TestCase):
    def test_non_https_scheme_is_rejected_without_dns_lookup(self):
        with patch("socket.getaddrinfo") as dns:
            with self.assertRaises(creds.UnsafeEndpointError):
                creds.validate_safe_https_endpoint("http://crm.example.com/webhook")
        dns.assert_not_called()

    def test_missing_hostname_is_rejected(self):
        with self.assertRaises(creds.UnsafeEndpointError):
            creds.validate_safe_https_endpoint("https:///no-host")

    def test_unresolvable_hostname_is_rejected(self):
        with patch("socket.getaddrinfo", side_effect=socket.gaierror("not found")):
            with self.assertRaises(creds.UnsafeEndpointError):
                creds.validate_safe_https_endpoint("https://nowhere.example.com/webhook")

    def test_loopback_address_is_rejected(self):
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            with self.assertRaises(creds.UnsafeEndpointError):
                creds.validate_safe_https_endpoint("https://localhost.example.com/webhook")

    def test_private_address_is_rejected(self):
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("10.0.0.5", 443))]):
            with self.assertRaises(creds.UnsafeEndpointError):
                creds.validate_safe_https_endpoint("https://internal.example.com/webhook")

    def test_link_local_metadata_address_is_rejected(self):
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("169.254.169.254", 443))]):
            with self.assertRaises(creds.UnsafeEndpointError):
                creds.validate_safe_https_endpoint("https://metadata.example.com/webhook")

    def test_multicast_and_unspecified_addresses_are_rejected(self):
        for bad_ip in ("224.0.0.1", "0.0.0.0"):
            with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", (bad_ip, 443))]):
                with self.assertRaises(creds.UnsafeEndpointError):
                    creds.validate_safe_https_endpoint("https://bad.example.com/webhook")

    def test_any_unsafe_address_among_multiple_results_is_rejected(self):
        """A multi-homed hostname where only one resolved address is unsafe
        must still be rejected -- an attacker only needs one bad address to
        be reachable."""
        with patch(
            "socket.getaddrinfo",
            return_value=[(2, 1, 6, "", ("8.8.8.8", 443)), (2, 1, 6, "", ("127.0.0.1", 443))],
        ):
            with self.assertRaises(creds.UnsafeEndpointError):
                creds.validate_safe_https_endpoint("https://multi-homed.example.com/webhook")

    def test_public_https_address_is_accepted(self):
        with patch("socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO):
            creds.validate_safe_https_endpoint("https://crm.example.com/webhook")  # does not raise


class CrmCredentialStoreTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant_a = Tenant(name="Tenant A")
        self.tenant_b = Tenant(name="Tenant B")
        self.db.add_all([self.tenant_a, self.tenant_b])
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_at_least_one_field_is_required(self):
        with self.assertRaises(ValueError):
            creds.set_crm_credential(self.db, self.tenant_a.id, endpoint="", api_key="", signing_secret="")

    def test_unsafe_endpoint_is_rejected_at_save_time(self):
        with self.assertRaises(creds.UnsafeEndpointError):
            creds.set_crm_credential(self.db, self.tenant_a.id, endpoint="http://not-https.example.com/webhook")

    @patch("socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_stored_credential_round_trips(self, _dns):
        creds.set_crm_credential(
            self.db, self.tenant_a.id,
            endpoint="https://crm.example.com/api/integrations/leads",
            api_key="key-12345678",
            signing_secret="secret-abcdef",
        )
        stored = creds.get_crm_credential(self.db, self.tenant_a.id)
        self.assertEqual("https://crm.example.com/api/integrations/leads", stored["endpoint"])
        self.assertEqual("key-12345678", stored["api_key"])
        self.assertEqual("secret-abcdef", stored["signing_secret"])

    @patch("socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_encrypted_at_rest_is_never_plaintext_in_the_database_row(self, _dns):
        creds.set_crm_credential(
            self.db, self.tenant_a.id,
            endpoint="https://crm.example.com/api/integrations/leads",
            api_key="super-secret-key",
            signing_secret="super-secret-signing",
        )
        row = self.db.scalar(select(CrmCredential).where(CrmCredential.tenant_id == self.tenant_a.id))
        self.assertNotIn("super-secret-key", row.credential_ciphertext)
        self.assertNotIn("super-secret-signing", row.credential_ciphertext)

    @patch("socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_partial_update_merges_onto_existing_fields(self, _dns):
        creds.set_crm_credential(
            self.db, self.tenant_a.id,
            endpoint="https://crm.example.com/webhook", api_key="first-key", signing_secret="first-secret",
        )
        creds.set_crm_credential(self.db, self.tenant_a.id, api_key="rotated-key")
        stored = creds.get_crm_credential(self.db, self.tenant_a.id)
        self.assertEqual("rotated-key", stored["api_key"])
        self.assertEqual("https://crm.example.com/webhook", stored["endpoint"])
        self.assertEqual("first-secret", stored["signing_secret"])

    @patch("socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_tenant_a_credential_is_never_returned_for_tenant_b(self, _dns):
        creds.set_crm_credential(
            self.db, self.tenant_a.id,
            endpoint="https://a.example.com/webhook", api_key="tenant-a-key", signing_secret="tenant-a-secret",
        )
        self.assertIsNone(creds.get_crm_credential(self.db, self.tenant_b.id))
        resolved_b = creds.resolve_crm_credentials(self.db, self.tenant_b.id)
        self.assertNotEqual("tenant-a-key", resolved_b["api_key"])

    def test_resolve_falls_back_to_shared_env_when_tenant_has_no_credential(self):
        with patch.dict(os.environ, {
            "CRM_INTEGRATION_URL": "https://shared.example.com/webhook",
            "CRM_INTEGRATION_API_KEY": "shared-key",
            "CRM_INTEGRATION_SIGNING_SECRET": "shared-secret",
        }):
            resolved = creds.resolve_crm_credentials(self.db, self.tenant_a.id)
        self.assertEqual("https://shared.example.com/webhook", resolved["endpoint"])
        self.assertEqual("shared-key", resolved["api_key"])
        self.assertEqual("shared-secret", resolved["signing_secret"])

    @patch("socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_status_never_includes_plaintext_fields(self, _dns):
        creds.set_crm_credential(
            self.db, self.tenant_a.id,
            endpoint="https://crm.example.com/webhook", api_key="abcd1234", signing_secret="topsecret",
        )
        status = creds.crm_credential_status(self.db, self.tenant_a.id)
        self.assertTrue(status["configured"])
        self.assertEqual("1234", status["last_four"])
        serialized = str(status)
        self.assertNotIn("abcd1234", serialized)
        self.assertNotIn("topsecret", serialized)
        self.assertNotIn("https://crm.example.com/webhook", serialized)

    def test_status_for_unconfigured_tenant(self):
        status = creds.crm_credential_status(self.db, self.tenant_a.id)
        self.assertEqual({"configured": False, "last_four": None, "rotated_at": None}, status)

    @patch("socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_delete_falls_back_to_shared_env_again(self, _dns):
        creds.set_crm_credential(
            self.db, self.tenant_a.id,
            endpoint="https://crm.example.com/webhook", api_key="key", signing_secret="secret",
        )
        creds.delete_crm_credential(self.db, self.tenant_a.id)
        self.assertIsNone(creds.get_crm_credential(self.db, self.tenant_a.id))
        with patch.dict(os.environ, {
            "CRM_INTEGRATION_URL": "https://shared.example.com/webhook",
            "CRM_INTEGRATION_API_KEY": "shared-key",
            "CRM_INTEGRATION_SIGNING_SECRET": "shared-secret",
        }):
            resolved = creds.resolve_crm_credentials(self.db, self.tenant_a.id)
        self.assertEqual("https://shared.example.com/webhook", resolved["endpoint"])


if __name__ == "__main__":
    unittest.main()
