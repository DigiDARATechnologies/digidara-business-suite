import os
os.environ.setdefault("DATABASE_URL", "sqlite://")
import unittest
from unittest.mock import patch, Mock
from whatsapp_status_relay import relay_statuses

URL="https://crm.digidaraaibusiness.com/api/campaigns/meta-status-events"
PAYLOAD={"entry":[{"changes":[{"value":{"statuses":[{"id":"known","status":"delivered"}]}}]}]}
class RelayTests(unittest.TestCase):
    def test_new_domain_is_allowed_without_redirects(self):
        with patch.dict(os.environ,{"CRM_WHATSAPP_STATUS_URL":"https://crm.bizdara.com/api/campaigns/meta-status-events"}),patch("whatsapp_status_relay.httpx.post",return_value=Mock(status_code=200)) as post:
            relay_statuses(PAYLOAD,b"raw","sig")
            self.assertFalse(post.call_args.kwargs["follow_redirects"])

    def test_original_bytes_and_signature_preserved(self):
        with patch.dict(os.environ,{"CRM_WHATSAPP_STATUS_URL":URL}),patch("whatsapp_status_relay.httpx.post",return_value=Mock(status_code=200)) as post:
            relay_statuses(PAYLOAD,b"original-signed-bytes","sha256=signature")
            self.assertEqual(post.call_args.kwargs["content"],b"original-signed-bytes")
            self.assertEqual(post.call_args.kwargs["headers"]["X-Hub-Signature-256"],"sha256=signature")
            self.assertFalse(post.call_args.kwargs["follow_redirects"])
    def test_disabled_or_inbound_only_does_not_forward(self):
        with patch.dict(os.environ,{"CRM_WHATSAPP_STATUS_URL":""}),patch("whatsapp_status_relay.httpx.post") as post:
            relay_statuses(PAYLOAD,b"raw","sig");post.assert_not_called()
        with patch.dict(os.environ,{"CRM_WHATSAPP_STATUS_URL":URL}),patch("whatsapp_status_relay.httpx.post") as post:
            relay_statuses({"entry":[]},b"raw","sig");post.assert_not_called()
    def test_unavailable_crm_requests_retry(self):
        with patch.dict(os.environ,{"CRM_WHATSAPP_STATUS_URL":URL}),patch("whatsapp_status_relay.httpx.post",return_value=Mock(status_code=503)):
            with self.assertRaises(RuntimeError):relay_statuses(PAYLOAD,b"raw","sig")
    def test_untrusted_destination_rejected(self):
        with patch.dict(os.environ,{"CRM_WHATSAPP_STATUS_URL":"https://evil.example"}),patch("whatsapp_status_relay.httpx.post") as post:
            with self.assertRaises(RuntimeError):relay_statuses(PAYLOAD,b"raw","sig")
            post.assert_not_called()


class WebhookRelayOrderingTests(unittest.IsolatedAsyncioTestCase):
    async def test_retry_happens_before_inbound_claims(self):
        from unittest.mock import AsyncMock
        from fastapi import BackgroundTasks, HTTPException
        import routers.whatsapp as route
        request=Mock(headers={"X-Hub-Signature-256":"sig"})
        request.body=AsyncMock(return_value=b"raw")
        request.json=AsyncMock(return_value=PAYLOAD)
        with patch.object(route,"_verify_meta_signature",return_value=True),patch.object(route,"_process_webhook_payload") as inbound,patch("whatsapp_status_relay.relay_statuses",side_effect=RuntimeError("unavailable")):
            with self.assertRaises(HTTPException) as caught:
                await route.receive_webhook(request,BackgroundTasks(),Mock())
            self.assertEqual(caught.exception.status_code,503)
            inbound.assert_not_called()
    async def test_customer_owned_app_is_not_relayed(self):
        from unittest.mock import AsyncMock
        from fastapi import BackgroundTasks
        import routers.whatsapp as route
        request=Mock(headers={"X-Hub-Signature-256":"sig"})
        request.body=AsyncMock(return_value=b"raw")
        request.json=AsyncMock(return_value=PAYLOAD)
        with patch.object(route,"_verify_meta_signature",return_value=False),patch.object(route,"_verify_own_app_signature",return_value=True),patch.object(route,"_process_webhook_payload",return_value=[]) as inbound,patch("whatsapp_status_relay.relay_statuses") as relay:
            result=await route.receive_webhook(request,BackgroundTasks(),Mock())
            self.assertEqual(result,{"status":"ok"});inbound.assert_called_once();relay.assert_not_called()
