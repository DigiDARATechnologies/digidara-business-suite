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
    response.json.return_value = {"results": [{"event_id": "voice.call.completed:11", "status": "accepted" if status == 200 else "failed", "reason": f"HTTP {status}"}]}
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
        conn.cursor.return_value.rowcount = 1
        with patch("app.services.webhook_service._post", return_value=(False, 503, "HTTP 503")), \
             patch("app.services.webhook_service._log") as log:
            self.assertEqual(svc._deliver(conn, 42, SETTINGS, "", (), deadline=float("inf")), 0)
        self.assertEqual(log.call_args.args, (conn, 42, 11, "failed", 503, "HTTP 503"))
        self.assertTrue(log.call_args.kwargs["claim"])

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

    def test_retry_recovers_events_with_no_first_attempt(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{"tenant_id": 42}]
        with patch("app.services.webhook_service.get_settings", return_value=SETTINGS), patch("app.services.webhook_service._deliver", return_value=1) as deliver:
            self.assertEqual(svc.retry_due(conn), 1)
        sql = conn.cursor.return_value.execute.call_args.args[0]
        self.assertIn("w.id IS NULL", sql)
        self.assertIn("queued", sql)
        self.assertEqual(deliver.call_args.args[3], "")

    def test_bare_200_and_skipped_are_not_delivery(self):
        r = _response()
        r.json.return_value = {}
        with patch("app.services.webhook_service._validate_url"), patch("app.services.webhook_service.requests.post", return_value=r):
            self.assertFalse(svc._post({**SETTINGS, "url": "https://crm.example.com/api/integrations/inbound/token"}, svc._public_payload(_event()))[0])
        r.status_code = 422
        r.json.return_value = {"results": [{"event_id": "voice.call.completed:11", "status": "skipped", "reason": "Phone is required"}]}
        with patch("app.services.webhook_service._validate_url"), patch("app.services.webhook_service.requests.post", return_value=r):
            ok, _, error = svc._post({**SETTINGS, "url": "https://crm.example.com/api/integrations/inbound/token"}, svc._public_payload(_event()))
        self.assertFalse(ok)
        self.assertEqual(error, "skipped: Phone is required")

    def test_external_target_accepts_bare_2xx_and_rejects_redirect(self):
        r = _response()
        r.json.side_effect = ValueError("empty body")
        with patch("app.services.webhook_service._validate_url"), patch("app.services.webhook_service.requests.post", return_value=r):
            self.assertTrue(svc._post(SETTINGS, svc._public_payload(_event()))[0])
            r.status_code = 302
            self.assertFalse(svc._post(SETTINGS, svc._public_payload(_event()))[0])
        r.json.assert_not_called()

    def test_manual_delivery_works_with_auto_send_off(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [_event()]
        with patch("app.services.webhook_service._claim_delivery", return_value="claim"), patch("app.services.webhook_service._post", return_value=(True,200,None)) as post, patch("app.services.webhook_service._log", return_value=True):
            self.assertEqual(svc._deliver(conn, 42, {**SETTINGS,"auto_send":False}, "", (), float("inf")), 1)
        post.assert_called_once()
        self.assertIn("e.created_at>a.created_at", conn.cursor.return_value.execute.call_args.args[0])

    def test_disabled_tenants_do_not_consume_retry_budget(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{"tenant_id": 41}, {"tenant_id": 42}]
        with patch("app.services.webhook_service.get_settings", side_effect=[{**SETTINGS,"auto_send":False},SETTINGS]), patch("app.services.webhook_service._deliver", return_value=1) as deliver:
            self.assertEqual(svc.retry_due(conn, max_tenants=1), 1)
        self.assertEqual(deliver.call_args.args[1], 42)

    def test_configuring_webhook_does_not_backfill_history(self):
        # Exercise the real eligibility SQL against a disposable SQLite database.
        # Only connector placeholders/MySQL string helpers are adapted.
        import sqlite3
        raw = sqlite3.connect(":memory:")
        raw.row_factory = sqlite3.Row
        raw.create_function("SUBSTRING_INDEX", 3, lambda s, sep, n: s.split(sep)[n] if n < 0 else sep.join(s.split(sep)[:n]))
        raw.create_function("NOW", 0, lambda: "2026-10-13 12:00:00")
        raw.create_function("CONCAT", -1, lambda *values: "".join(str(value) for value in values))
        raw.executescript("""
            CREATE TABLE crm_outbox_events(id INTEGER,tenant_id INTEGER,event_key TEXT,event_type TEXT,payload_json TEXT,created_at TEXT);
            CREATE TABLE api_credentials(tenant_id INTEGER,provider TEXT,created_at TEXT);
            CREATE TABLE call_logs(id INTEGER,tenant_id INTEGER,qualification TEXT,status TEXT,customer_id INTEGER);
            CREATE TABLE customers(id INTEGER,tenant_id INTEGER,do_not_call INTEGER,phone TEXT);
            CREATE TABLE webhook_deliveries(id INTEGER,tenant_id INTEGER,outbox_event_id INTEGER,status TEXT,claim_token TEXT,claim_until TEXT,next_attempt_at TEXT);
            INSERT INTO api_credentials VALUES(42,'webhook','2026-10-13 10:00:00');
        """)
        class Cursor:
            def execute(self, sql, params):
                self.result = raw.execute(sql.replace("%s", "?"), params)
            def fetchall(self):
                return [dict(r) for r in self.result.fetchall()]
            def fetchone(self):
                row = self.result.fetchone()
                return dict(row) if row else None
        class Connection:
            def cursor(self):
                return Cursor()
        event = _event()
        raw.execute("INSERT INTO crm_outbox_events VALUES(?,?,?,?,?,?)", (11,42,event["event_key"],event["event_type"],event["payload_json"],"2026-10-12 09:00:00"))
        settings = {**SETTINGS,"auto_send":False}
        def record_delivery(db, tenant_id, event_id, status, code, error, **kwargs):
            raw.execute("INSERT INTO webhook_deliveries VALUES(?,?,?,?,?,?,?)", (event_id,tenant_id,event_id,status,None,None,None))
            return True
        with patch("app.services.webhook_service.get_settings", return_value=settings), patch("app.services.webhook_service._claim_delivery", return_value="claim"), patch("app.services.webhook_service._log", side_effect=record_delivery), patch("app.services.webhook_service._post", return_value=(True,200,None)) as post:
            self.assertEqual(svc.retry_due(Connection()), 0)
            self.assertEqual(svc.waiting_by_tier(Connection(),42)["total"], 0)
            post.assert_not_called()
            raw.execute("INSERT INTO crm_outbox_events VALUES(?,?,?,?,?,?)", (12,42,"voice.call.completed:12",event["event_type"],event["payload_json"],"2026-10-13 11:00:00"))
            self.assertEqual(svc.waiting_by_tier(Connection(),42)["unrated"], 1)
            self.assertEqual(svc.retry_due(Connection()), 0)
            post.assert_not_called()
            self.assertEqual(svc.send_now(Connection(),42,["unrated"]), {"delivered":1,"remaining":0})
            self.assertEqual(post.call_args.args[1]["event_id"], "voice.call.completed:12")
            settings["auto_send"] = True
            self.assertEqual(svc.retry_due(Connection()),0)  # Old history remains excluded.
            self.assertEqual(post.call_count,1)
        raw.close()


if __name__ == "__main__":
    unittest.main()
