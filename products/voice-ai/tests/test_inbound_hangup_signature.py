"""7 Oct 2026: inbound calls stayed "Live" forever. Plivo's application-level
hangup URL has no correlation_id, so the signature was checked with the
shared account instead of the tenant's own -> 403, call never closed."""

import unittest
from unittest.mock import MagicMock, patch

from app.api import plivo


class SigningTenantHintTests(unittest.TestCase):
    def test_tenant_found_from_the_call_uuid(self):
        with patch.object(plivo.call_log_service, "get_call_log_by_sid", return_value={"tenant_id": 7}):
            self.assertEqual(plivo._signing_tenant_hint(MagicMock(), {"CallUUID": "abc"}), 7)

    def test_falls_back_to_the_called_number(self):
        with patch.object(plivo.call_log_service, "get_call_log_by_sid", return_value=None), \
             patch.object(plivo.receptionist_service, "get_receptionist_by_number", return_value={"tenant_id": 3}):
            self.assertEqual(plivo._signing_tenant_hint(MagicMock(), {"CallUUID": "x", "To": "918031727125"}), 3)

    def test_owned_number_without_inbound_campaign_uses_the_owner(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {"tenant_id": 42}
        with patch.object(plivo.call_log_service, "get_call_log_by_sid", return_value=None), \
             patch.object(plivo.receptionist_service, "get_receptionist_by_number", return_value=None):
            self.assertEqual(plivo._signing_tenant_hint(db, {"CallUUID": "x", "To": "918031727125"}), 42)

    def test_unknown_stays_on_the_shared_account(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        with patch.object(plivo.call_log_service, "get_call_log_by_sid", return_value=None), \
             patch.object(plivo.receptionist_service, "get_receptionist_by_number", return_value=None):
            self.assertIsNone(plivo._signing_tenant_hint(db, {"CallUUID": "x", "To": "910000000000"}))


class HangupUsesTenantKeyTests(unittest.IsolatedAsyncioTestCase):
    async def test_hangup_without_correlation_is_verified_with_the_tenants_account(self):
        request = MagicMock()
        request.method = "POST"
        request.query_params = {}
        request.headers = {}

        async def form():
            return {"CallUUID": "abc", "To": "918031727125"}
        request.form = form
        provider = MagicMock()
        provider.validate_callback.return_value = True
        with patch.dict("os.environ", {"PLIVO_VALIDATE_SIGNATURES": "true"}), \
             patch.object(plivo, "_signing_tenant_hint", return_value=1), \
             patch.object(plivo, "get_telephony_provider", return_value=provider) as get_provider, \
             patch.object(plivo, "_callback_url", return_value="https://x/api/plivo/hangup"):
            await plivo._signed_form(request, MagicMock())
        self.assertEqual(get_provider.call_args.args[1], 1)


if __name__ == "__main__":
    unittest.main()
