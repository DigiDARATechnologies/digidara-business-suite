"""A provisioned number must answer inbound calls with no manual Plivo step.

Real 2026-10-04: tenant 1 bought 918031727125 through the website; it was
moved into the tenant's subaccount but never attached to an Application, and
the receptionist stayed on the old shared number. Every Plivo call is mocked.
"""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services import plivo_provisioning_service as provisioning

CREDS = {"auth_id": "SATENANT", "auth_token": "tok", "from_number": "+918031727125"}
BASE = "https://voice.example.test"
DESIRED = {
    "answer_url": f"{BASE}/api/plivo/inbound",
    "fallback_answer_url": f"{BASE}/api/plivo/fallback",
    "hangup_url": f"{BASE}/api/plivo/hangup",
}


def _run_ensure(fake_client, creds=CREDS):
    with patch.dict(os.environ, {"WEBHOOK_BASE_URL": BASE}), \
         patch.object(provisioning.tenant_credentials_service, "get_credential", return_value=creds), \
         patch.object(provisioning.plivo, "RestClient", return_value=fake_client) as rest:
        result = provisioning.ensure_tenant_inbound_application(MagicMock(), 1)
    return result, rest


class EnsureTenantInboundApplicationTests(unittest.TestCase):
    def test_creates_application_in_tenant_subaccount_and_attaches_number(self):
        client = MagicMock()
        client.numbers.get.return_value = SimpleNamespace(application=None)
        client.applications.create.return_value = SimpleNamespace(app_id="APP1")
        result, rest = _run_ensure(client)

        rest.assert_called_once_with(auth_id="SATENANT", auth_token="tok")
        kwargs = client.applications.create.call_args.kwargs
        self.assertEqual(kwargs["answer_url"], DESIRED["answer_url"])
        self.assertEqual(kwargs["fallback_answer_url"], DESIRED["fallback_answer_url"])
        client.numbers.update.assert_called_once_with(number="918031727125", app_id="APP1")
        self.assertEqual(result, {"app_id": "APP1", "number": "918031727125", "changed": True})

    def test_in_sync_application_is_left_alone(self):
        client = MagicMock()
        client.numbers.get.return_value = SimpleNamespace(application="/v1/Account/X/Application/APP1/")
        client.applications.get.return_value = SimpleNamespace(**DESIRED)
        result, _ = _run_ensure(client)
        client.applications.update.assert_not_called()
        client.applications.create.assert_not_called()
        self.assertFalse(result["changed"])

    def test_drifted_urls_are_updated(self):
        client = MagicMock()
        client.numbers.get.return_value = SimpleNamespace(application="/v1/Account/X/Application/APP1/")
        client.applications.get.return_value = SimpleNamespace(
            answer_url="https://old.test/api/plivo/inbound",
            fallback_answer_url=DESIRED["fallback_answer_url"], hangup_url=DESIRED["hangup_url"],
        )
        result, _ = _run_ensure(client)
        client.applications.update.assert_called_once()
        self.assertTrue(result["changed"])

    def test_tenant_without_own_number_is_skipped(self):
        client = MagicMock()
        result, rest = _run_ensure(client, creds={"auth_id": "SATENANT", "auth_token": "tok"})
        self.assertIsNone(result)
        rest.assert_not_called()


class PointReceptionistsTests(unittest.TestCase):
    def test_moves_receptionists_on_old_shared_or_empty_number_only(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = [
            {"id": 1, "phone_number_normalized": "918031805656"},  # shared .env number
            {"id": 2, "phone_number_normalized": ""},              # none yet
            {"id": 3, "phone_number_normalized": "914400000000"},  # tenant's own other DID
        ]
        with patch.dict(os.environ, {"PLIVO_FROM_NUMBER": "+918031805656"}):
            moved = provisioning.point_receptionists_to_number(conn, 1, "+918031727125")
        self.assertEqual(moved, 2)
        updated_ids = [c.args[1][2] for c in cursor.execute.call_args_list if "UPDATE" in c.args[0]]
        self.assertEqual(updated_ids, [1, 2])


class ProvisionNumberInboundTests(unittest.TestCase):
    def test_purchase_survives_an_inbound_setup_failure(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = {
            "status": "accepted", "plivo_compliance_id": "compliance-abc",
        }
        with patch.object(provisioning, "validate_number_policy", return_value="918031727125"), \
             patch.object(provisioning, "_check_compliance_application"), \
             patch.object(provisioning, "_ensure_subaccount", return_value={"auth_id": "SATENANT", "auth_token": "tok"}), \
             patch.object(provisioning, "_main_account_client", return_value=MagicMock()), \
             patch.object(provisioning.tenant_credentials_service, "get_credential", return_value={}), \
             patch.object(provisioning.tenant_credentials_service, "set_credential"), \
             patch.object(provisioning, "ensure_tenant_inbound_application", side_effect=RuntimeError("plivo down")):
            result = provisioning.provision_number(conn, 1, "918031727125", "compliance-abc")
        self.assertEqual(result["number"], "918031727125")
        self.assertIn("plivo down", result["inbound"]["error"])


if __name__ == "__main__":
    unittest.main()
