import os
import unittest
from unittest.mock import MagicMock, patch

from app.services.telephony.factory import get_telephony_provider
from app.services.telephony.plivo_provider import PlivoProvider, automatic_machine_hangup_enabled

CLEAN = {"PLIVO_MACHINE_HANGUP_TENANT_IDS": "", "PLIVO_NO_MACHINE_HANGUP_TENANT_IDS": ""}


def call_options(tenant):
    client = MagicMock()
    client.calls.create.return_value = {"request_uuid": "test"}
    provider = PlivoProvider("id", "token", "+918000000000", client=client, tenant_id=tenant)
    provider.create_call(to="to", answer_url="a", ring_url="r", hangup_url="h", fallback_url="f", time_limit_seconds=900)
    return client.calls.create.call_args.kwargs


class MachineHangupPolicyTests(unittest.TestCase):
    def test_off_by_default_so_answered_calls_are_never_cut(self):
        # 2026-11-18: AMD hung up 5 of 6 answered calls to real people in workspace 42.
        with patch.dict(os.environ, CLEAN):
            for tenant in (42, 54, None):
                with self.subTest(tenant=tenant):
                    options = call_options(tenant)
                    self.assertNotIn("machine_detection", options)
                    self.assertNotIn("machine_detection_time", options)
                    self.assertEqual(900, options["time_limit"])
                    self.assertFalse(automatic_machine_hangup_enabled(tenant))

    def test_opt_in_per_workspace(self):
        with patch.dict(os.environ, {**CLEAN, "PLIVO_MACHINE_HANGUP_TENANT_IDS": "54, invalid"}):
            self.assertEqual("hangup", call_options(54)["machine_detection"])
            self.assertEqual(5000, call_options(54)["machine_detection_time"])
            self.assertNotIn("machine_detection", call_options(42))
            self.assertNotIn("machine_detection", call_options(None))

    def test_opt_in_for_all_and_explicit_opt_out_still_wins(self):
        env = {**CLEAN, "PLIVO_MACHINE_HANGUP_TENANT_IDS": "all", "PLIVO_NO_MACHINE_HANGUP_TENANT_IDS": "12"}
        with patch.dict(os.environ, env):
            self.assertEqual("hangup", call_options(42)["machine_detection"])
            self.assertEqual("hangup", call_options(None)["machine_detection"])
            self.assertNotIn("machine_detection", call_options(12))

    def test_factory_preserves_authenticated_workspace_not_number_owner(self):
        creds = {"auth_id": "owner", "auth_token": "secret", "from_number": "+918000000000"}
        with patch.dict(os.environ, {**CLEAN, "PLIVO_MACHINE_HANGUP_TENANT_IDS": "7"}), \
             patch("app.services.tenant_credentials_service.resolve_plivo_credentials", return_value=creds):
            provider = get_telephony_provider(MagicMock(), 12)
            self.assertEqual(12, provider.tenant_id)
            self.assertFalse(automatic_machine_hangup_enabled(provider.tenant_id))


class MachineAnswerCallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_machine_flag_hangs_up_only_for_opted_in_workspace(self):
        from app.api import plivo

        for tenant in (12, 42):
            request = MagicMock()
            request.base_url = "https://voice.test/"
            request.headers = {}
            db = MagicMock()
            env = {**CLEAN, "PLIVO_MACHINE_HANGUP_TENANT_IDS": "42", "SKIP_LANGUAGE_PROMPT": "true"}
            with patch.dict(os.environ, env), \
                 patch.object(plivo, "_signed_form", return_value={"CallUUID": "test", "Machine": "true"}), \
                 patch.object(plivo, "_bind", return_value={"id": 1, "tenant_id": tenant, "provider_call_id": "test"}), \
                 patch.object(plivo, "_stream_urls", return_value=("wss://voice.test/stream", "https://voice.test/record", "https://voice.test/status")), \
                 patch.object(plivo.call_log_service, "update_call_log_status"):
                response = await plivo.answer(request, customer_id=1, campaign_id=2, correlation_id="test", db=db)
            xml = response.body.decode()
            with self.subTest(tenant=tenant):
                if tenant == 12:
                    self.assertNotIn("<Hangup", xml)
                    self.assertIn("<Stream", xml)
                else:
                    self.assertIn("<Hangup", xml)


if __name__ == "__main__":
    unittest.main()
