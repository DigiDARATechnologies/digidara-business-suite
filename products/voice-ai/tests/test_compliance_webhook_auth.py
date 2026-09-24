"""BUG-006 (Voice AI Bugs, Medium, Security): unauthenticated compliance webhook.

POST /api/plivo/compliance-webhook accepted any body shaped like a Plivo callback
(no signature is documented for the Compliance API), so an anonymous caller could
mark ANY tenant's number-compliance application approved or rejected. The
callback URL registered with Plivo now carries a per-tenant HMAC token that the
webhook verifies; a valid token can only touch that tenant's own application.
"""

import os
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.database.db import get_db
from app.main import app
from app.services import plivo_provisioning_service as provisioning

SECRET = {"PLIVO_COMPLIANCE_WEBHOOK_SECRET": "test-secret-0123456789abcdef"}
PAYLOAD = {"compliance_id": "cmp-1", "status": "accepted"}


class TokenTests(unittest.TestCase):
    def test_tokens_are_deterministic_per_tenant_and_differ_between_tenants(self):
        with patch.dict(os.environ, SECRET):
            self.assertEqual(provisioning.compliance_callback_token(1), provisioning.compliance_callback_token(1))
            self.assertNotEqual(provisioning.compliance_callback_token(1), provisioning.compliance_callback_token(2))

    def test_verify_accepts_only_the_matching_tenant_token(self):
        with patch.dict(os.environ, SECRET):
            token = provisioning.compliance_callback_token(1)
            self.assertTrue(provisioning.verify_compliance_callback(1, token))
            self.assertFalse(provisioning.verify_compliance_callback(2, token), "another tenant's token")
            self.assertFalse(provisioning.verify_compliance_callback(1, token[:-1] + ("0" if token[-1] != "0" else "1")))
            for bad in ("", None, "x", "0" * 64):
                self.assertFalse(provisioning.verify_compliance_callback(1, bad))
            for tenant in (None, "", "abc"):
                self.assertFalse(provisioning.verify_compliance_callback(tenant, token))

    def test_no_secret_configured_fails_closed(self):
        with patch.dict(os.environ, {"PLIVO_COMPLIANCE_WEBHOOK_SECRET": "", "PLIVO_STREAM_TOKEN_SECRET": "", "JWT_SECRET": ""}):
            with self.assertRaises(provisioning.ProvisioningError):
                provisioning.compliance_callback_token(1)
            self.assertFalse(provisioning.verify_compliance_callback(1, "anything"))

    def test_short_secrets_are_not_accepted(self):
        with patch.dict(os.environ, {"PLIVO_COMPLIANCE_WEBHOOK_SECRET": "short", "PLIVO_STREAM_TOKEN_SECRET": "", "JWT_SECRET": ""}):
            self.assertEqual("", provisioning._callback_secret())


class WebhookEndpointTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        app.dependency_overrides[get_db] = lambda: self.db
        self.addCleanup(app.dependency_overrides.clear)
        env = patch.dict(os.environ, SECRET)
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app, raise_server_exceptions=False)

    def _post(self, **params):
        with patch.object(provisioning, "handle_compliance_webhook") as handler:
            response = self.client.post("/api/plivo/compliance-webhook", params=params, json=PAYLOAD)
        return response, handler

    def test_no_token_is_refused_and_touches_nothing(self):
        for params in ({}, {"tenant": "1"}, {"token": "x"}, {"tenant": "1", "token": ""}):
            with self.subTest(params=params):
                response, handler = self._post(**params)
                self.assertEqual(403, response.status_code)
                handler.assert_not_called()

    def test_a_forged_or_other_tenants_token_is_refused(self):
        other = provisioning.compliance_callback_token(2)
        for params in ({"tenant": "1", "token": "0" * 64}, {"tenant": "1", "token": other}, {"tenant": "abc", "token": other}):
            with self.subTest(params=params):
                response, handler = self._post(**params)
                self.assertIn(response.status_code, (403, 422), "refused (422 when the tenant is not even a number)")
                handler.assert_not_called()

    def test_the_real_token_updates_only_that_tenants_application(self):
        response, handler = self._post(tenant="1", token=provisioning.compliance_callback_token(1))
        self.assertEqual(200, response.status_code)
        self.assertEqual({"status": "ok"}, response.json())
        self.assertEqual(1, handler.call_count)
        self.assertEqual(1, handler.call_args.kwargs["tenant_id"])

    def test_without_a_configured_secret_the_endpoint_refuses_everything(self):
        with patch.dict(os.environ, {"PLIVO_COMPLIANCE_WEBHOOK_SECRET": "", "PLIVO_STREAM_TOKEN_SECRET": "", "JWT_SECRET": ""}):
            response, handler = self._post(tenant="1", token="0" * 64)
        self.assertEqual(403, response.status_code)
        handler.assert_not_called()


class HandlerIsTenantScopedTests(unittest.TestCase):
    def test_the_update_and_read_are_restricted_to_the_tenant(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchone.return_value = {"id": 1, "status": "accepted"}
        provisioning.handle_compliance_webhook(conn, PAYLOAD, tenant_id=7)
        (update_sql, update_values), (select_sql, select_values) = [c.args for c in cursor.execute.call_args_list]
        self.assertIn("AND tenant_id=%s", update_sql)
        self.assertEqual(("accepted",), update_values[:1])
        self.assertEqual(("cmp-1", 7), update_values[2:])
        self.assertIn("AND tenant_id=%s", select_sql)
        self.assertEqual(("cmp-1", 7), select_values)

    def test_without_a_tenant_the_old_unscoped_behaviour_is_kept_for_direct_callers(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = {}
        provisioning.handle_compliance_webhook(conn, PAYLOAD)
        self.assertNotIn("tenant_id", conn.cursor.return_value.execute.call_args_list[0].args[0])


if __name__ == "__main__":
    unittest.main()
