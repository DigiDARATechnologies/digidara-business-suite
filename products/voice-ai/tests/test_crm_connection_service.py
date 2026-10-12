"""One-time manual CRM link from Voice AI Settings (crm_connection_service)."""
import hashlib
import hmac
import json
import os
import unittest
from unittest.mock import MagicMock, patch

import requests

from app.services import crm_connection_service as svc
from app.services.crm_connection_service import CrmConnectionError

ENV = {
    "CRM_INTEGRATION_URL": "https://crm.example.com/api/integrations/leads",
    "CRM_INTEGRATION_API_KEY": "test-key",
    "CRM_INTEGRATION_SIGNING_SECRET": "test-secret",
    "CRM_CONNECT_BASE_URL": "",
}


def _response(status, body):
    response = MagicMock()
    response.status_code = status
    response.json.return_value = body
    return response


def _db(name="DigiDARA"):
    db = MagicMock()
    db.cursor.return_value.fetchone.return_value = {"name": name}
    return db


@patch.dict(os.environ, ENV)
class CrmConnectionServiceTests(unittest.TestCase):
    def test_connect_redeems_code_signed_for_this_tenant(self):
        with patch("app.services.crm_connection_service.requests.post",
                   return_value=_response(200, {"connected": True, "crm_workspace_name": "DigiDARA Technologies"})) as post:
            result = svc.connect(_db(), 42, " ABCD-EFGH-JKLM ")

        self.assertEqual(result, {"connected": True, "crm_workspace_name": "DigiDARA Technologies"})
        url = post.call_args.args[0]
        body = post.call_args.kwargs["data"]
        headers = post.call_args.kwargs["headers"]
        self.assertEqual(url, "https://crm.example.com/api/integrations/connect/redeem")
        self.assertEqual(json.loads(body), {
            "code": "ABCD-EFGH-JKLM", "source_system": "voice_ai",
            "source_tenant_id": "42", "source_tenant_name": "DigiDARA",
        })
        expected = hmac.new(b"test-secret", headers["X-CRM-Timestamp"].encode() + b"." + body, hashlib.sha256).hexdigest()
        self.assertEqual(headers["X-CRM-Signature"], expected)
        self.assertEqual(headers["X-CRM-API-Key"], "test-key")

    def test_crm_rejection_message_is_passed_through(self):
        with patch("app.services.crm_connection_service.requests.post",
                   return_value=_response(400, {"message": "This connect code is invalid or has expired."})):
            with self.assertRaises(CrmConnectionError) as ctx:
                svc.connect(_db(), 42, "WRONG")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("invalid or has expired", str(ctx.exception))

    def test_empty_code_never_calls_crm(self):
        with patch("app.services.crm_connection_service.requests.post") as post:
            with self.assertRaises(CrmConnectionError) as ctx:
                svc.connect(_db(), 42, "  ")
        self.assertEqual(ctx.exception.status_code, 400)
        post.assert_not_called()

    def test_unreachable_crm_is_a_502(self):
        with patch("app.services.crm_connection_service.requests.post", side_effect=requests.ConnectionError("down")):
            with self.assertRaises(CrmConnectionError) as ctx:
                svc.get_status(42)
        self.assertEqual(ctx.exception.status_code, 502)

    def test_status_and_disconnect_name_only_this_tenant(self):
        with patch("app.services.crm_connection_service.requests.post",
                   return_value=_response(200, {"connected": True, "crm_workspace_name": "X"})) as post:
            self.assertTrue(svc.get_status(42)["connected"])
            svc.disconnect(42)
        paths = [call.args[0].rsplit("/", 1)[-1] for call in post.call_args_list]
        self.assertEqual(paths, ["status", "unlink"])
        for call in post.call_args_list:
            self.assertEqual(json.loads(call.kwargs["data"])["source_tenant_id"], "42")

    @patch.dict(os.environ, {"CRM_INTEGRATION_URL": "", "CRM_CONNECT_BASE_URL": ""})
    def test_unconfigured_server_is_a_503(self):
        with self.assertRaises(CrmConnectionError) as ctx:
            svc.get_status(42)
        self.assertEqual(ctx.exception.status_code, 503)

    @patch.dict(os.environ, {"CRM_CONNECT_BASE_URL": "https://other.example.com/api/integrations/"})
    def test_explicit_base_url_overrides_the_derived_one(self):
        with patch("app.services.crm_connection_service.requests.post",
                   return_value=_response(200, {"connected": False})) as post:
            svc.get_status(42)
        self.assertEqual(post.call_args.args[0], "https://other.example.com/api/integrations/connect/status")


@patch.dict(os.environ, ENV)
class SharedCrmDeliveryTests(unittest.TestCase):
    def test_any_tenant_without_own_crm_uses_the_shared_digidara_crm(self):
        """DigiDARA CRM enforces the per-tenant link itself, so the shared
        connection is no longer limited to one workspace."""
        from app.services import tenant_credentials_service as creds

        with patch.object(creds, "get_credential", return_value=None):
            resolved = creds.resolve_crm_credentials(MagicMock(), 42)
        self.assertEqual(resolved, {
            "endpoint": "https://crm.example.com/api/integrations/leads",
            "api_key": "test-key",
            "signing_secret": "test-secret",
        })


if __name__ == "__main__":
    unittest.main()
