import hashlib
import hmac
import json
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from app.services import crm_outbox_service

API_KEY = "crm-api-key-123"
SIGNING_SECRET = "crm-signing-secret-456"
CALL_LOG = {
    "id": 77,
    "tenant_id": 9,
    "customer_id": 4,
    "provider_call_id": "plivo-call-abc",
    "summary": "Wanted GenAI course fee details; callback on Monday",
    "quick_summary": "Course fee enquiry; follow-up Monday",
    "qualification": "qualified",
    "lead_score": 80,
    "outcome": "callback_requested",
    "followup_required": True,
    "followup_date": datetime(2026, 9, 14),
    "updated_at": datetime(2026, 9, 12, 10, 44, 0),
}
CUSTOMER = {
    "name": "Priya",
    "email": "priya@example.com",
    "phone": "919876543210",
    "investigated_course": "GenAI Course",
    "internship_or_course": "course",
}


def _resolved_credentials(endpoint="https://crm.example.com/api/integrations/leads"):
    return {"endpoint": endpoint, "api_key": API_KEY, "signing_secret": SIGNING_SECRET}


class CrmOutboxEnqueueTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        # First cursor.execute is the customer SELECT (fetchone), second the INSERT IGNORE.
        cursor = self.db.cursor.return_value
        cursor.fetchone.return_value = dict(CUSTOMER)
        cursor.lastrowid = 11

    def _insert_params(self):
        return self.db.cursor.return_value.execute.call_args_list[1].args

    def test_enqueues_stable_idempotency_key_and_external_id(self):
        crm_outbox_service.enqueue_completed_call(self.db, dict(CALL_LOG))
        sql, params = self._insert_params()
        self.assertIn("INSERT IGNORE", sql)
        self.assertEqual("voice.call.completed:77", params[1])
        self.assertEqual("voice-ai:call:77", params[2])
        # Stable across a second enqueue attempt (e.g. duplicate finalization).
        crm_outbox_service.enqueue_completed_call(self.db, dict(CALL_LOG))
        self.assertEqual(params, self._insert_params()[1])

    def test_payload_carries_full_crm_contract(self):
        crm_outbox_service.enqueue_completed_call(self.db, dict(CALL_LOG))
        payload = json.loads(self._insert_params()[1][3])
        self.assertEqual("voice.call.completed", payload["event_type"])
        self.assertEqual("voice.call.completed:77", payload["event_id"])
        self.assertEqual("voice_ai", payload["source_system"])
        self.assertEqual("inperson", payload["source"])
        self.assertEqual("voice-ai:call:77", payload["external_id"])
        self.assertEqual(9, payload["tenant_id"])
        self.assertEqual("2026-09-12T10:44:00Z", payload["external_created_at"])
        self.assertEqual("Priya", payload["name"])
        self.assertEqual("919876543210", payload["phone"])
        self.assertEqual("priya@example.com", payload["email"])
        self.assertEqual("GenAI Course", payload["service"])
        self.assertEqual("course", payload["lead_category"])
        self.assertIn("callback on Monday", payload["summary"])
        self.assertEqual(80, payload["lead_score"])
        self.assertEqual("callback_requested", payload["outcome"])
        self.assertTrue(payload["followup_required"])
        self.assertEqual("2026-09-14T00:00:00Z", payload["followup_date"])

    def test_lead_category_reflects_internship_interest_instead_of_always_course(self):
        """Regression: lead_category used to be hardcoded to "course" for every
        call regardless of customers.internship_or_course, silently mislabeling
        internship enquiries in CRM."""
        self.db.cursor.return_value.fetchone.return_value = dict(
            CUSTOMER, internship_or_course="Internship"
        )
        crm_outbox_service.enqueue_completed_call(self.db, dict(CALL_LOG))
        payload = json.loads(self._insert_params()[1][3])
        self.assertEqual("internship", payload["lead_category"])

    def test_transcript_is_never_sent_to_crm(self):
        log = dict(CALL_LOG, transcript="full raw conversation transcript")
        crm_outbox_service.enqueue_completed_call(self.db, log)
        self.assertNotIn("transcript", json.loads(self._insert_params()[1][3]))

    def test_customer_without_phone_is_not_enqueued(self):
        self.db.cursor.return_value.fetchone.return_value = dict(CUSTOMER, phone="")
        self.assertEqual(0, crm_outbox_service.enqueue_completed_call(self.db, dict(CALL_LOG)))
        execute_sqls = [call.args[0] for call in self.db.cursor.return_value.execute.call_args_list]
        self.assertFalse(any("INSERT IGNORE" in sql for sql in execute_sqls))

    def test_missing_customer_row_is_not_enqueued(self):
        self.db.cursor.return_value.fetchone.return_value = None
        self.assertEqual(0, crm_outbox_service.enqueue_completed_call(self.db, dict(CALL_LOG)))
        execute_sqls = [call.args[0] for call in self.db.cursor.return_value.execute.call_args_list]
        self.assertFalse(any("INSERT IGNORE" in sql for sql in execute_sqls))


class CrmSignatureTests(unittest.TestCase):
    def test_signature_matches_crm_receiver_algorithm(self):
        body = b'{"name": "Priya"}'
        timestamp = "1726123456"
        expected = hmac.new(
            SIGNING_SECRET.encode(), timestamp.encode() + b"." + body, hashlib.sha256
        ).hexdigest()
        self.assertEqual(
            expected, crm_outbox_service._crm_signature(SIGNING_SECRET, timestamp, body)
        )


class CrmOutboxDeliveryTests(unittest.TestCase):
    def _event(self, payload_json):
        return {
            "id": 1, "tenant_id": 9, "event_key": "voice.call.completed:77",
            "payload_json": payload_json, "attempt_count": 0,
        }

    def _deliver(self, event, post_side_effect=None):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [event]
        conn.cursor.return_value.rowcount = 1
        with patch.object(
            crm_outbox_service, "resolve_crm_credentials",
            return_value=_resolved_credentials(),
        ), patch.object(
            crm_outbox_service, "validate_safe_https_endpoint", return_value=None,
        ), patch("requests.post") as mock_post:
            if post_side_effect is not None:
                mock_post.side_effect = post_side_effect
            else:
                mock_post.return_value = MagicMock(status_code=200)
                mock_post.return_value.json.return_value = {"results": [{"event_id": event["event_key"], "status": "accepted"}]}
            delivered = crm_outbox_service.deliver_pending(conn)
        return delivered, mock_post, conn

    def test_delivery_sends_crm_authentication_headers(self):
        payload_json = json.dumps({"external_id": "voice-ai:call:77"})
        delivered, mock_post, _ = self._deliver(self._event(payload_json))
        self.assertEqual(1, delivered)
        kwargs = mock_post.call_args.kwargs
        self.assertFalse(kwargs["allow_redirects"])
        headers = kwargs["headers"]
        self.assertEqual(API_KEY, headers["X-CRM-API-Key"])
        timestamp = headers["X-CRM-Timestamp"]
        self.assertLessEqual(abs(int(__import__("time").time()) - int(timestamp)), 300)
        expected = hmac.new(
            SIGNING_SECRET.encode(),
            timestamp.encode() + b"." + payload_json.encode(),
            hashlib.sha256,
        ).hexdigest()
        self.assertEqual(expected, headers["X-CRM-Signature"])
        self.assertEqual("voice.call.completed:77", headers["Idempotency-Key"])
        # The signed body is the exact persisted payload_json bytes.
        self.assertEqual(payload_json.encode(), kwargs["data"])

    def test_deliver_pending_with_a_tenant_id_scopes_the_select_to_that_tenant(self):
        """A manual "sync now" click (POST /integrations/crm/sync) must
        never be able to deliver another tenant's events as a side effect."""
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = []
        crm_outbox_service.deliver_pending(conn, tenant_id=9)
        sql, params = conn.cursor.return_value.execute.call_args.args
        self.assertIn("tenant_id=%s", sql)
        self.assertIn(9, params)

    def test_deliver_pending_without_a_tenant_id_keeps_the_original_unscoped_query(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = []
        crm_outbox_service.deliver_pending(conn)
        sql, params = conn.cursor.return_value.execute.call_args.args
        self.assertNotIn("tenant_id=%s", sql)

    def test_modified_body_would_fail_receiver_signature_check(self):
        """Tampering with the body after signing must invalidate the signature."""
        payload_json = json.dumps({"external_id": "voice-ai:call:77"})
        _, mock_post, _ = self._deliver(self._event(payload_json))
        headers = mock_post.call_args.kwargs["headers"]
        tampered_body = payload_json.replace("77", "78").encode()
        self.assertNotEqual(
            headers["X-CRM-Signature"],
            crm_outbox_service._crm_signature(
                SIGNING_SECRET, headers["X-CRM-Timestamp"], tampered_body
            ),
        )

    def test_receiver_401_marks_event_failed_for_retry(self):
        delivered, _, conn = self._deliver(
            self._event("{}"), post_side_effect=Exception("401 Client Error"),
        )
        self.assertEqual(0, delivered)
        update_sql, update_params = conn.cursor.return_value.execute.call_args_list[-1].args
        self.assertIn("'gave_up','failed'", update_sql)
        self.assertIn("Transport error", update_params[1])

    @patch.dict("os.environ", {}, clear=True)
    def test_no_configuration_keeps_events_pending_for_later_retry(self):
        self.assertEqual(0, crm_outbox_service.deliver_pending(MagicMock()))

    def test_missing_api_key_keeps_events_pending(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [self._event("{}")]
        conn.cursor.return_value.rowcount = 1
        with patch.object(
            crm_outbox_service, "resolve_crm_credentials",
            return_value={"endpoint": "https://crm.example.com/h", "api_key": "", "signing_secret": "s"},
        ), patch("requests.post") as mock_post:
            self.assertEqual(0, crm_outbox_service.deliver_pending(conn))
        mock_post.assert_not_called()

    def test_unsafe_endpoint_is_never_requested_and_the_event_fails(self):
        """SSRF defense-in-depth: an endpoint saved before validate_safe_
        https_endpoint existed, or whose DNS record changed after it was
        saved, must still be re-checked immediately before the actual
        request -- not just at save time in set_credential. requests.post
        must never be called for an unsafe destination."""
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [self._event("{}")]
        conn.cursor.return_value.rowcount = 1
        with patch.object(
            crm_outbox_service, "resolve_crm_credentials",
            return_value=_resolved_credentials(endpoint="https://169.254.169.254/hook"),
        ), patch.object(
            crm_outbox_service, "validate_safe_https_endpoint",
            side_effect=crm_outbox_service.UnsafeEndpointError("unsafe"),
        ), patch("requests.post") as mock_post:
            delivered = crm_outbox_service.deliver_pending(conn)
        mock_post.assert_not_called()
        self.assertEqual(0, delivered)
        update_sql, update_params = conn.cursor.return_value.execute.call_args_list[-1].args
        self.assertIn("'gave_up','failed'", update_sql)
        self.assertIn("UnsafeEndpointError", update_params[1])


if __name__ == "__main__":
    unittest.main()



class AcceptanceDeliveryTests(unittest.TestCase):
    def test_skipped_is_not_delivered_and_reason_is_retained(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{"id": 1, "tenant_id": 42, "event_key": "event", "payload_json": "{}"}]
        conn.cursor.return_value.rowcount = 1
        response = MagicMock(status_code=422)
        response.json.return_value = {"results": [{"event_id": "event", "status": "skipped", "reason": "Phone is required"}]}
        stats = {key: 0 for key in ("accepted", "rejected", "failed", "gave_up", "created", "updated")}
        with patch("app.services.crm_outbox_service.resolve_crm_credentials", return_value=_resolved_credentials()), patch("app.services.crm_outbox_service.validate_safe_https_endpoint"), patch("requests.post", return_value=response):
            self.assertEqual(crm_outbox_service.deliver_pending(conn, tenant_id=42, stats=stats), 0)
        self.assertEqual(stats["rejected"], 1)
        self.assertTrue(any("status='rejected'" in str(call.args) and "next_attempt_at=NULL" in str(call.args) for call in conn.cursor.return_value.execute.call_args_list))
        self.assertTrue(any("Phone is required" in str(call.args) for call in conn.cursor.return_value.execute.call_args_list))

    def test_retryable_failure_stops_at_max_attempts(self):
        for count, expected in ((0, "failed"), (crm_outbox_service.MAX_ATTEMPTS - 1, "gave_up")):
            conn = MagicMock()
            conn.cursor.return_value.rowcount = 1
            conn.cursor.return_value.fetchall.return_value = [{"id": 1, "tenant_id": 42, "event_key": "event", "payload_json": "{}", "attempt_count": count}]
            response = MagicMock(status_code=503)
            response.json.return_value = {"results": [{"event_id": "event", "status": "failed", "reason": "Temporary failure"}]}
            stats = {key: 0 for key in ("accepted", "rejected", "failed", "gave_up", "created", "updated")}
            with patch("app.services.crm_outbox_service.resolve_crm_credentials", return_value=_resolved_credentials()), patch("app.services.crm_outbox_service.validate_safe_https_endpoint"), patch("requests.post", return_value=response):
                self.assertEqual(crm_outbox_service.deliver_pending(conn, tenant_id=42, stats=stats), 0)
            self.assertEqual(stats[expected], 1)
            sql, params = conn.cursor.return_value.execute.call_args.args
            self.assertIn("'gave_up','failed'", sql)
            self.assertEqual(params[0], crm_outbox_service.MAX_ATTEMPTS)
            self.assertIn("Temporary failure", params[1])

    def test_preexisting_failure_at_cap_is_not_sent_again(self):
        conn = MagicMock()
        conn.cursor.return_value.rowcount = 1
        conn.cursor.return_value.fetchall.return_value = [{"id": 1, "tenant_id": 42, "event_key": "event", "payload_json": "{}", "attempt_count": crm_outbox_service.MAX_ATTEMPTS}]
        with patch("app.services.crm_outbox_service.resolve_crm_credentials", return_value=_resolved_credentials()), patch("requests.post") as post:
            self.assertEqual(crm_outbox_service.deliver_pending(conn, tenant_id=42), 0)
        post.assert_not_called()
        self.assertIn("status='gave_up'", conn.cursor.return_value.execute.call_args.args[0])

    def test_concurrent_claim_loser_never_posts(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{"id": 1, "tenant_id": 42, "event_key": "event", "payload_json": "{}"}]
        with patch("app.services.crm_outbox_service.resolve_crm_credentials", return_value=_resolved_credentials()), patch("app.services.crm_outbox_service.validate_safe_https_endpoint"), patch("app.services.crm_outbox_service._claim_event", return_value=None), patch("requests.post") as post:
            self.assertEqual(crm_outbox_service.deliver_pending(conn, tenant_id=42), 0)
        post.assert_not_called()


class SyncTenantTests(unittest.TestCase):
    """One "Sync Voice AI" click drains the queue in batches within a time budget."""

    def test_keeps_sending_batches_until_the_queue_is_empty(self):
        with patch("app.services.crm_outbox_service.deliver_pending", side_effect=[20, 20, 3, 0]) as deliver,              patch("app.services.crm_outbox_service.count_waiting", return_value=0):
            result = crm_outbox_service.sync_tenant(MagicMock(), 42)
        self.assertEqual(result["delivered"], 43)
        self.assertEqual(result["remaining"], 0)
        self.assertEqual(deliver.call_count, 4)
        self.assertTrue(all(call.kwargs["tenant_id"] == 42 for call in deliver.call_args_list))

    def test_stops_when_a_batch_makes_no_progress_and_reports_what_is_left(self):
        with patch("app.services.crm_outbox_service.deliver_pending", return_value=0) as deliver,              patch("app.services.crm_outbox_service.count_waiting", return_value=7):
            result = crm_outbox_service.sync_tenant(MagicMock(), 42)
        self.assertEqual(result["remaining"], 7)
        self.assertEqual(result["delivered"], 0)
        deliver.assert_called_once()

    def test_stops_at_the_time_budget(self):
        with patch("app.services.crm_outbox_service.deliver_pending", return_value=20) as deliver,              patch("app.services.crm_outbox_service.count_waiting", return_value=60):
            result = crm_outbox_service.sync_tenant(MagicMock(), 42, time_budget=0)
        self.assertEqual(result["remaining"], 60)
        self.assertEqual(result["delivered"], 0)
        deliver.assert_not_called()

    def test_deadline_leaves_unstarted_events_untouched(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{"id": 1, "tenant_id": 42}]
        with patch("app.services.crm_outbox_service.resolve_crm_credentials") as resolve:
            delivered = crm_outbox_service.deliver_pending(conn, tenant_id=42, deadline=0)
        self.assertEqual(delivered, 0)
        resolve.assert_not_called()



class TierFilterTests(unittest.TestCase):
    """CRM's hot/warm/cold/unrated filter on "Sync Voice AI"."""

    def test_chosen_tiers_become_a_parameterised_filter(self):
        sql, params = crm_outbox_service._tier_filter(["warm", "hot", "bogus"])
        self.assertIn("IN (%s,%s)", sql)
        self.assertEqual(params, ("hot", "warm"))

    def test_no_selection_matches_nothing_and_none_means_all(self):
        self.assertEqual(crm_outbox_service._tier_filter([]), (" AND 1=0", ()))
        self.assertEqual(crm_outbox_service._tier_filter(None), ("", ()))

    def test_scoped_delivery_passes_the_tier_params_before_the_limit(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = []
        crm_outbox_service.deliver_pending(conn, tenant_id=42, tiers=["cold", "unrated"])
        sql, params = conn.cursor.return_value.execute.call_args.args
        self.assertIn("LEFT JOIN call_logs", sql)
        self.assertEqual(params, (42, "cold", "unrated", 20))

    def test_label_is_attached_to_the_signed_payload_and_unrated_is_null(self):
        for tier, expected in (("hot", "hot"), ("unrated", None)):
            conn = MagicMock()
            event = {"id": 5, "tenant_id": 42, "event_key": "voice.call.completed:5",
                     "payload_json": json.dumps({"name": "Priya"}), "tier": tier}
            conn.cursor.return_value.fetchall.return_value = [event]
            conn.cursor.return_value.rowcount = 1
            response = MagicMock(status_code=200)
            response.json.return_value = {"results": [{"event_id": event["event_key"], "status": "accepted"}]}
            response.raise_for_status.return_value = None
            with patch("app.services.crm_outbox_service.resolve_crm_credentials",
                       return_value={"endpoint": "https://crm.example.com/api/integrations/leads", "api_key": "k", "signing_secret": "s"}),                  patch("app.services.crm_outbox_service.validate_safe_https_endpoint"),                  patch("app.services.crm_outbox_service.requests.post", return_value=response) as post:
                self.assertEqual(crm_outbox_service.deliver_pending(conn, tenant_id=42), 1)
            sent = json.loads(post.call_args.kwargs["data"])
            self.assertEqual(sent["qualification"], expected)

    def test_waiting_by_tier_fills_every_tier_and_totals(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = [{"tier": "hot", "waiting": 3}, {"tier": "unrated", "waiting": 2}]
        conn.cursor.return_value.fetchone.return_value = {"waiting": 16}
        self.assertEqual(crm_outbox_service.waiting_by_tier(conn, 42),
                         {"hot": 3, "warm": 0, "cold": 0, "unrated": 2, "not_called": 16, "total": 21})

    def test_uncalled_customers_are_queued_once_as_contact_only_leads(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = [{"id": 7, "name": "agalya", "phone": "7418471502", "email": None, "created_at": None}]
        cursor.rowcount = 1
        self.assertEqual(crm_outbox_service.enqueue_uncalled_customers(conn, 42), 1)
        select_sql = cursor.execute.call_args_list[0].args[0]
        self.assertIn("do_not_call", select_sql)
        self.assertIn("status='completed'", select_sql)
        insert_sql, params = cursor.execute.call_args_list[1].args
        self.assertIn("INSERT IGNORE", insert_sql)
        self.assertEqual(params[:4], (42, "voice.customer.added:7", "voice.customer.added", "voice-ai:customer:7"))
        payload = json.loads(params[4])
        self.assertIsNone(payload["qualification"])
        self.assertEqual(payload["phone"], "7418471502")

    def test_not_called_is_only_queued_when_chosen(self):
        with patch("app.services.crm_outbox_service.enqueue_uncalled_customers") as enqueue,              patch("app.services.crm_outbox_service.deliver_pending", return_value=0),              patch("app.services.crm_outbox_service.count_waiting", return_value=0):
            crm_outbox_service.sync_tenant(MagicMock(), 42, tiers=["hot"])
            enqueue.assert_not_called()
            conn = MagicMock()
            conn.cursor.return_value.fetchone.return_value = {"waiting": 0}
            crm_outbox_service.sync_tenant(conn, 42, tiers=["not_called"])
            enqueue.assert_called_once()


if __name__ == "__main__":
    unittest.main()
