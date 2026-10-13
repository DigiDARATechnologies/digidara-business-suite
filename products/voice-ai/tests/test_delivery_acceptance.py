import unittest
from unittest.mock import MagicMock
from app.services.delivery_acceptance import acceptance
from app.services import crm_outbox_service as outbox, webhook_service as webhook


class AcceptanceTests(unittest.TestCase):
    def response(self, result=None, code=200):
        r = MagicMock(status_code=code)
        r.json.return_value = {"results": [result]} if result else {}
        return r

    def test_bare_success_and_wrong_event_do_not_acknowledge(self):
        self.assertEqual(acceptance(self.response(), "event")[0], "failed")
        self.assertEqual(acceptance(self.response({"event_id": "other", "status": "accepted"}), "event")[0], "failed")

    def test_explicit_acceptance_and_rejection_with_redacted_reason(self):
        self.assertEqual(acceptance(self.response({"event_id": "event", "status": "accepted"}), "event")[0], "accepted")
        status, reason, _ = acceptance(self.response({"event_id": "event", "status": "skipped", "reason": "Bad https://user:password@host/token?key=secret"}, 422), "event")
        self.assertEqual(status, "skipped")
        self.assertNotIn("password", reason)
        self.assertNotIn("token", reason)
        self.assertNotIn("secret", reason)

    def test_redirect_cannot_acknowledge(self):
        self.assertEqual(acceptance(self.response({"event_id": "event", "status": "accepted"}, 302), "event")[0], "failed")

    def test_claim_loser_cannot_send_and_expired_claim_is_recoverable(self):
        for claim_fn in (outbox._claim_event, webhook._claim_delivery):
            c = MagicMock()
            c.cursor.return_value.rowcount = 0
            self.assertIsNone(claim_fn(c, 42, 11))
            c.cursor.return_value.rowcount = 1
            self.assertIsNotNone(claim_fn(c, 42, 11))
            sql, params = c.cursor.return_value.execute.call_args.args
            self.assertIn("claim_until<=NOW()", sql)
            self.assertIn("tenant_id=%s", sql)
            c.commit.assert_called()

    def test_stale_webhook_claim_cannot_overwrite_delivery(self):
        conn = MagicMock()
        conn.cursor.return_value.rowcount = 0
        self.assertFalse(webhook._log(conn, 42, 11, "delivered", 200, None, claim="stale"))
        sql, params = conn.cursor.return_value.execute.call_args.args
        self.assertIn("claim_token=%s", sql)
        self.assertEqual(params[-1], "stale")
