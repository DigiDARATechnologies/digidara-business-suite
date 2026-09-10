import json
import unittest
from unittest.mock import MagicMock, patch

from app.services import crm_outbox_service


class CrmOutboxTests(unittest.TestCase):
    def test_enqueue_uses_stable_call_idempotency_key(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 11
        crm_outbox_service.enqueue_completed_call(db, {
            "id": 77, "tenant_id": 9, "customer_id": 4, "summary": "summary",
            "qualification": "qualified", "lead_score": 80,
        })
        sql, params = db.cursor.return_value.execute.call_args.args
        self.assertIn("INSERT IGNORE", sql)
        self.assertEqual("voice.call.completed:77", params[1])
        self.assertEqual("77", params[2])
        self.assertEqual(9, json.loads(params[3])["tenant_id"])

    @patch.dict("os.environ", {}, clear=True)
    def test_no_configuration_keeps_events_pending_for_later_retry(self):
        self.assertEqual(0, crm_outbox_service.deliver_pending(MagicMock()))

    def test_unsafe_endpoint_is_never_requested_and_the_event_fails(self):
        """SSRF defense-in-depth: an endpoint saved before validate_safe_
        https_endpoint existed, or whose DNS record changed after it was
        saved, must still be re-checked immediately before the actual
        request -- not just at save time in set_credential. requests.post
        must never be called for an unsafe destination."""
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{
            "id": 1, "tenant_id": 9, "event_key": "voice.call.completed:1",
            "payload_json": "{}", "attempt_count": 0,
        }]
        with patch.object(
            crm_outbox_service, "resolve_crm_credentials",
            return_value={"endpoint": "https://169.254.169.254/hook", "signing_secret": "s"},
        ), patch.object(
            crm_outbox_service, "validate_safe_https_endpoint",
            side_effect=crm_outbox_service.UnsafeEndpointError("unsafe"),
        ), patch("requests.post") as mock_post:
            delivered = crm_outbox_service.deliver_pending(conn)
        mock_post.assert_not_called()
        self.assertEqual(0, delivered)
        update_sql, update_params = conn.cursor.return_value.execute.call_args_list[-1].args
        self.assertIn("status='failed'", update_sql)
        self.assertIn("UnsafeEndpointError", update_params[0])


if __name__ == "__main__":
    unittest.main()
