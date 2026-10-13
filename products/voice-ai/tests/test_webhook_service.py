"""Outgoing lead webhook (webhook_service)."""
import hashlib
import hmac
import json
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.services import webhook_service as svc
from app.services.webhook_service import WebhookError

SETTINGS = {"url": "https://hooks.example.com/voice", "secret": "whsec_test", "auto_send": True}


def _event(**overrides):
    event = {
        "id": 11, "tenant_id": 42, "event_key": "voice.call.completed:11", "event_type": "voice.call.completed",
        "tier": "hot",
        "payload_json": json.dumps({
            "name": "Priya", "phone": "919876543210", "email": "p@example.com", "lead_score": 82,
            "course_name": "GenAI", "lead_category": "course", "summary": "Wants fees",
            "outcome": "callback_requested", "followup_required": True, "external_created_at": "2026-10-12T10:00:00Z",
        }),
    }
    event.update(overrides)
    return event


def _response(status=200, text=""):
    response = MagicMock()
    response.status_code = status
    response.text = text
    return response


class PayloadAndSigningTests(unittest.TestCase):
    def test_public_payload_is_stable_and_has_no_internal_fields(self):
        body = svc._public_payload(_event())
        self.assertEqual(body["event"], "lead.call_completed")
        self.assertEqual(body["event_id"], "voice.call.completed:11")
        self.assertEqual(body["lead"]["temperature"], "hot")
        self.assertEqual(body["lead"]["score"], 82)
        self.assertEqual(body["lead"]["interest"], "GenAI")
        self.assertNotIn("payload_json", json.dumps(body))

    def test_unlabelled_and_contact_only_temperatures(self):
        self.assertEqual(svc._public_payload(_event(tier="unrated"))["lead"]["temperature"], "unrated")
        contact = svc._public_payload(_event(tier="not_called", event_type="voice.customer.added"))
        self.assertEqual(contact["event"], "lead.added")
        self.assertEqual(contact["lead"]["temperature"], "not_called")

    def test_request_is_signed_over_timestamp_and_raw_body_without_redirects(self):
        with patch("app.services.webhook_service._validate_url"), \
             patch("app.services.webhook_service.requests.post", return_value=_response()) as post:
            ok, status, error = svc._post(SETTINGS, svc._public_payload(_event()))
        self.assertEqual((ok, status, error), (True, 200, None))
        headers = post.call_args.kwargs["headers"]
        body = post.call_args.kwargs["data"]
        expected = "sha256=" + hmac.new(b"whsec_test", headers["X-DigiDARA-Timestamp"].encode() + b"." + body, hashlib.sha256).hexdigest()
        self.assertEqual(headers["X-DigiDARA-Signature"], expected)
        self.assertEqual(headers["Idempotency-Key"], "voice.call.completed:11")
        self.assertFalse(post.call_args.kwargs["allow_redirects"])

    def test_non_2xx_is_a_failure_with_the_status(self):
        with patch("app.services.webhook_service._validate_url"), \
             patch("app.services.webhook_service.requests.post", return_value=_response(500, "boom")):
            ok, status, error = svc._post(SETTINGS, svc._public_payload(_event()))
        self.assertEqual((ok, status), (False, 500))
        self.assertIn("HTTP 500", error)

    def test_unsafe_url_is_never_requested(self):
        with patch("app.services.webhook_service.requests.post") as post:
            ok, _status, error = svc._post({**SETTINGS, "url": "http://169.254.169.254/latest"}, svc._public_payload(_event()))
        self.assertFalse(ok)
        self.assertIn("Webhook URL", error)
        post.assert_not_called()

    def test_transport_error_does_not_leak_url_credentials(self):
        import requests
        with patch("app.services.webhook_service._validate_url"), patch("app.services.webhook_service.requests.post",
             side_effect=requests.ConnectionError("https://user:password@host/secret-token?key=secret")):
            ok, status, error = svc._post(SETTINGS, svc._public_payload(_event()))
        self.assertFalse(ok)
        self.assertEqual(error, "Transport error: ConnectionError")

    def test_response_body_and_legacy_errors_are_redacted(self):
        with patch("app.services.webhook_service._validate_url"), patch("app.services.webhook_service.requests.post", return_value=_response(500, "secret-token and password")):
            _, _, error = svc._post(SETTINGS, svc._public_payload(_event()))
        self.assertNotIn("secret-token", error)
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{"id": 1, "is_test": True, "status": "failed", "attempt_count": 1,
            "response_code": 500, "last_error": "https://user:password@host/token?q=secret", "payload_json": None,
            "updated_at": __import__("datetime").datetime.now(), "next_attempt_at": None}]
        self.assertEqual(svc.recent_deliveries(conn, 42)[0]["error"], "HTTP 500; delivery failed")


class SettingsTests(unittest.TestCase):
    def test_first_save_generates_and_returns_the_secret_once(self):
        stored = {}
        with patch("app.services.webhook_service._validate_url", side_effect=lambda url: url), \
             patch("app.services.webhook_service.get_credential", side_effect=lambda db, t, p: stored.get("v")), \
             patch("app.services.webhook_service.set_credential", side_effect=lambda db, t, p, f: stored.update(v=f)):
            first = svc.save_settings(MagicMock(), 42, "https://hooks.example.com/a", True)
            second = svc.save_settings(MagicMock(), 42, "https://hooks.example.com/b", False)
        self.assertTrue(first["secret"].startswith("whsec_"))
        self.assertNotIn("secret", second)
        self.assertEqual(stored["v"]["secret"], first["secret"])
        self.assertEqual(stored["v"]["auto_send"], "0")

    def test_rotate_issues_a_new_secret(self):
        stored = {"v": {"url": "https://hooks.example.com/a", "secret": "whsec_old", "auto_send": "1"}}
        with patch("app.services.webhook_service.get_credential", side_effect=lambda db, t, p: stored.get("v")), \
             patch("app.services.webhook_service.set_credential", side_effect=lambda db, t, p, f: stored.update(v=f)):
            result = svc.rotate_secret(MagicMock(), 42)
        self.assertNotEqual(result["secret"], "whsec_old")
        self.assertEqual(stored["v"]["secret"], result["secret"])

    def test_private_url_is_rejected_with_a_webhook_message(self):
        with self.assertRaises(WebhookError) as ctx:
            svc._validate_url("https://localhost/hook")
        self.assertIn("Webhook URL", str(ctx.exception))

    def test_generic_credentials_route_cannot_write_the_webhook(self):
        from app.api.integrations import CredentialInput, upsert_credential

        with self.assertRaises(HTTPException) as ctx:
            upsert_credential("webhook", CredentialInput(fields={"url": "x", "secret": "y"}), admin={"tenant_id": 42}, db=MagicMock())
        self.assertEqual(ctx.exception.status_code, 405)


class DeliveryTests(unittest.TestCase):
    def test_automatic_send_only_when_switched_on(self):
        with patch("app.services.webhook_service.get_settings", return_value={**SETTINGS, "auto_send": False}), \
             patch("app.services.webhook_service._deliver") as deliver:
            self.assertFalse(svc.send_event_now(MagicMock(), 42, "voice.call.completed:11"))
        deliver.assert_not_called()
        with patch("app.services.webhook_service.get_settings", return_value=SETTINGS), \
             patch("app.services.webhook_service._deliver", return_value=1) as deliver:
            self.assertTrue(svc.send_event_now(MagicMock(), 42, "voice.call.completed:11"))
        self.assertEqual(deliver.call_args.args[4], ("voice.call.completed:11",))

    def test_each_attempt_is_logged_per_event(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [_event()]
        with patch("app.services.webhook_service._post", return_value=(False, 503, "HTTP 503")), \
             patch("app.services.webhook_service._log") as log:
            self.assertEqual(svc._deliver(conn, 42, SETTINGS, "", (), deadline=float("inf")), 0)
        log.assert_called_once_with(conn, 42, 11, "failed", 503, "HTTP 503")

    def test_send_now_filters_by_label_and_queues_not_called_only_when_chosen(self):
        counts = {"hot": 0, "warm": 2, "cold": 0, "unrated": 0, "not_called": 0, "total": 2}
        with patch("app.services.webhook_service.get_settings", return_value=SETTINGS), \
             patch("app.services.webhook_service._deliver", side_effect=[3, 0]) as deliver, \
             patch("app.services.webhook_service.waiting_by_tier", return_value=counts), \
             patch("app.services.crm_outbox_service.enqueue_uncalled_customers") as enqueue:
            result = svc.send_now(MagicMock(), 42, ["hot"])
        self.assertEqual(result, {"delivered": 3, "remaining": 0})
        self.assertEqual(deliver.call_args_list[0].args[4], ("hot",))
        enqueue.assert_not_called()

    def test_send_now_without_a_webhook_is_404(self):
        with patch("app.services.webhook_service.get_settings", return_value=None):
            with self.assertRaises(WebhookError) as ctx:
                svc.send_now(MagicMock(), 42, ["hot"])
        self.assertEqual(ctx.exception.status_code, 404)

    def test_retry_skips_workspaces_with_automatic_sending_off(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{"tenant_id": 42}]
        with patch("app.services.webhook_service.get_settings", return_value={**SETTINGS, "auto_send": False}), \
             patch("app.services.webhook_service._deliver") as deliver:
            svc.retry_due(conn)
        deliver.assert_not_called()

    def test_failed_attempts_back_off_and_eventually_give_up(self):
        conn = MagicMock()
        svc._log(conn, 42, 11, "failed", 500, "HTTP 500")
        sql, params = conn.cursor.return_value.execute.call_args.args
        self.assertIn("gave_up", sql)
        self.assertIn("POW(2, attempt_count)", sql)
        self.assertEqual(params[-1], svc.MAX_ATTEMPTS)


if __name__ == "__main__":
    unittest.main()
