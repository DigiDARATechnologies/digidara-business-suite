"""BUG-022 (Voice AI Bugs, Medium): partial credential save erased the other fields and mixed tenant/shared values.

1. PUT /integrations/credentials/{provider} rebuilt the whole set from the request,
   so saving only `auth_token` overwrote `auth_id` and `from_number` with empty
   strings -- silently breaking the integration.
2. The resolvers picked each field independently: stored value or shared env value.
   A tenant that saved only its own CRM endpoint got the OPERATOR's shared api key
   and signing secret attached and delivered to a tenant-controlled URL; a Plivo
   auth id could be paired with someone else's token.

Runs against a real encrypted store (a tiny in-memory api_credentials table).
"""

import json
import os
import unittest
from unittest.mock import patch

from cryptography.fernet import Fernet

from app.services import tenant_credentials_service as creds

KEY = Fernet.generate_key().decode()
SHARED = {
    "PLIVO_AUTH_ID": "shared-id", "PLIVO_AUTH_TOKEN": "shared-token", "PLIVO_FROM_NUMBER": "+911111111111",
    "CRM_INTEGRATION_URL": "https://shared-crm.example/leads", "CRM_INTEGRATION_API_KEY": "shared-api-key",
    "CRM_INTEGRATION_SIGNING_SECRET": "shared-signing-secret", "OPENAI_API_KEY": "sk-shared",
}
PUBLIC_DNS = [(2, 1, 6, "", ("8.8.8.8", 443))]


class _Cursor:
    def __init__(self, store):
        self.store, self._row = store, None

    def execute(self, sql, params=()):
        if sql.lstrip().startswith("INSERT INTO api_credentials"):
            self.store[(params[0], params[1])] = params[2]
        elif "SELECT credential_ciphertext" in sql:
            ciphertext = self.store.get((params[0], params[1]))
            self._row = {"credential_ciphertext": ciphertext} if ciphertext else None
        else:
            raise AssertionError(f"unexpected SQL: {sql[:60]}")

    def fetchone(self):
        return self._row


class _Db:
    def __init__(self):
        self.store = {}

    def cursor(self):
        return _Cursor(self.store)

    def commit(self):
        pass


class _EnvCase(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"DATA_ENCRYPTION_KEY": KEY, **SHARED})
        env.start()
        self.addCleanup(env.stop)
        self.db = _Db()


class PartialSaveTests(_EnvCase):
    def test_saving_only_the_token_keeps_the_other_fields(self):
        creds.set_credential(self.db, 1, "plivo", {"auth_id": "tenant-id", "auth_token": "old-token", "from_number": "+912222222222"})
        creds.set_credential(self.db, 1, "plivo", {"auth_token": "new-token"})
        self.assertEqual(
            {"auth_id": "tenant-id", "auth_token": "new-token", "from_number": "+912222222222"},
            creds.get_credential(self.db, 1, "plivo"),
        )

    def test_blank_fields_never_overwrite_stored_values(self):
        creds.set_credential(self.db, 1, "plivo", {"auth_id": "tenant-id", "auth_token": "tok", "from_number": "+912222222222"})
        creds.set_credential(self.db, 1, "plivo", {"auth_id": "", "auth_token": "  ", "from_number": "+913333333333"})
        stored = creds.get_credential(self.db, 1, "plivo")
        self.assertEqual(("tenant-id", "tok", "+913333333333"), (stored["auth_id"], stored["auth_token"], stored["from_number"]))

    def test_a_first_save_must_be_complete(self):
        for provider, fields, missing in (
            ("plivo", {"auth_id": "only-id"}, "auth_token"),
            ("plivo", {"from_number": "+91"}, "auth_id"),
            ("crm", {"endpoint": "https://crm.example.com/x", "signing_secret": "s"}, "api_key"),
        ):
            with self.subTest(provider=provider, fields=list(fields)):
                with patch("socket.getaddrinfo", return_value=PUBLIC_DNS):
                    with self.assertRaises(ValueError) as raised:
                        creds.set_credential(self.db, 9, provider, fields)
                self.assertIn(missing, str(raised.exception))
                self.assertIsNone(creds.get_credential(self.db, 9, provider), "nothing half-saved")

    def test_rotating_one_crm_field_merges_into_the_stored_set(self):
        with patch("socket.getaddrinfo", return_value=PUBLIC_DNS):
            creds.set_credential(self.db, 1, "crm", {"endpoint": "https://crm.example.com/leads", "api_key": "k", "signing_secret": "s"})
            creds.set_credential(self.db, 1, "crm", {"signing_secret": "rotated"})
        stored = creds.get_credential(self.db, 1, "crm")
        self.assertEqual(("https://crm.example.com/leads", "k", "rotated"), (stored["endpoint"], stored["api_key"], stored["signing_secret"]))

    def test_the_endpoint_is_revalidated_when_changed_by_a_partial_update(self):
        with patch("socket.getaddrinfo", return_value=PUBLIC_DNS):
            creds.set_credential(self.db, 1, "crm", {"endpoint": "https://crm.example.com/leads", "api_key": "k", "signing_secret": "s"})
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("169.254.169.254", 443))]):
            with self.assertRaises(creds.UnsafeEndpointError):
                creds.set_credential(self.db, 1, "crm", {"endpoint": "https://metadata.example/"})


class ResolversNeverMixOwnersTests(_EnvCase):
    def _store_raw(self, tenant_id, provider, fields):
        """Bypass set_credential to simulate a row saved by the old, partial code."""
        self.db.store[(tenant_id, provider)] = creds._fernet().encrypt(json.dumps(fields).encode()).decode()

    def test_crm_tenant_endpoint_never_gets_the_shared_key_or_secret(self):
        self._store_raw(1, "crm", {"endpoint": "https://tenant.example/hook", "api_key": "", "signing_secret": "tenant-secret"})
        resolved = creds.resolve_crm_credentials(self.db, 1)
        self.assertNotIn("https://tenant.example/hook", resolved.values())
        self.assertNotIn("tenant-secret", resolved.values())
        self.assertEqual(
            {"endpoint": SHARED["CRM_INTEGRATION_URL"], "api_key": SHARED["CRM_INTEGRATION_API_KEY"], "signing_secret": SHARED["CRM_INTEGRATION_SIGNING_SECRET"]},
            resolved,
            "an incomplete tenant set means the WHOLE shared set, never a blend",
        )

    def test_a_complete_crm_set_is_used_entirely_and_ignores_the_shared_values(self):
        self._store_raw(1, "crm", {"endpoint": "https://tenant.example/hook", "api_key": "tk", "signing_secret": "ts"})
        self.assertEqual({"endpoint": "https://tenant.example/hook", "api_key": "tk", "signing_secret": "ts"}, creds.resolve_crm_credentials(self.db, 1))

    def test_plivo_id_and_token_always_come_from_the_same_owner(self):
        self._store_raw(1, "plivo", {"auth_id": "tenant-id", "auth_token": "", "from_number": ""})
        resolved = creds.resolve_plivo_credentials(self.db, 1)
        self.assertEqual(("shared-id", "shared-token"), (resolved["auth_id"], resolved["auth_token"]), "no tenant-id + shared-token pairing")

        self._store_raw(2, "plivo", {"auth_id": "tenant-id", "auth_token": "tenant-token", "from_number": ""})
        resolved = creds.resolve_plivo_credentials(self.db, 2)
        self.assertEqual(("tenant-id", "tenant-token"), (resolved["auth_id"], resolved["auth_token"]))

    def test_nothing_stored_still_uses_the_shared_environment(self):
        self.assertEqual("shared-id", creds.resolve_plivo_credentials(self.db, 5)["auth_id"])
        # DigiDARA CRM is multi-tenant and accepts only workspaces linked by a
        # Settings connect code, so every tenant may use the shared connection.
        self.assertEqual(SHARED["CRM_INTEGRATION_URL"], creds.resolve_crm_credentials(self.db, 1)["endpoint"])
        self.assertEqual(SHARED["CRM_INTEGRATION_URL"], creds.resolve_crm_credentials(self.db, 5)["endpoint"])
        self.assertEqual("sk-shared", creds.resolve_openai_api_key(self.db, 5))


if __name__ == "__main__":
    unittest.main()
