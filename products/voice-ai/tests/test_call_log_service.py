"""Tests for finalize_call_log's follow-up tracking.

Regression coverage for a real bug found via a live call (call-log 53): the
post-call Groq analysis correctly classified a customer's callback request
(lead_status='callback_requested') and extracted a followup_date, but the
final UPDATE statement never included followup_required/followup_date/
joining_date/reminder_consent/reminder_call_date at all — so a real,
explicit customer callback request was silently discarded.
"""

import json
import unittest
from unittest.mock import MagicMock, patch

from app.services import call_log_service, crm_outbox_service, groq_service


def _mock_db(existing_row):
    db = MagicMock()
    cursor = MagicMock()
    db.cursor.return_value = cursor
    # First SELECT returns the pre-existing row; the final re-SELECT after
    # the UPDATE returns the same row (good enough — we assert on the
    # UPDATE call's own params, not the re-read).
    cursor.fetchone.side_effect = [existing_row, existing_row]
    # finalize_call_log also looks up any confirmed appointments for this
    # call (by log["id"]) to preserve them in the summary -- none of these
    # tests are about that feature, so default to "no confirmed appointments".
    cursor.fetchall.return_value = []
    return db, cursor


def _base_row(**overrides):
    row = {
        "id": 53, "tenant_id": 27, "customer_id": 16, "created_at": "2026-08-21 16:30:00",
        "transcript": "user: hello\nassistant: hi",
        "summary": "", "quick_summary": "",
        "lead_score": None, "lead_status": None, "qualification": None,
        "followup_required": False, "followup_date": None,
        "joining_date": None, "reminder_consent": None,
        "reminder_call_date": None, "call_status": "queued", "status": "queued",
    }
    row.update(overrides)
    return row


def _update_params(cursor):
    # finalize_call_log's UPDATE is always the last cursor.execute call before
    # the re-SELECT; find it by matching on the SQL text.
    for call in cursor.execute.call_args_list:
        sql = call.args[0]
        if "UPDATE call_logs" in sql and "followup_required" in sql:
            return call.args[1]
    raise AssertionError("Did not find the finalize UPDATE call")


class CallbackRequestTrackingTests(unittest.TestCase):
    def test_post_call_shared_ai_usage_is_attributed_to_the_call_tenant(self):
        analysis = json.dumps({"summary": "Done", "quick_summary": "Done"})
        observed = []
        with patch.object(groq_service, "client", MagicMock()), \
             patch.object(groq_service, "analyze_conversation", return_value=analysis):
            for tenant_id, call_id in ((11, 101), (22, 202)):
                row = _base_row(id=call_id, tenant_id=tenant_id)
                db, cursor = _mock_db(row)
                call_log_service.finalize_call_log(
                    db, f"sid-usage-{tenant_id}", "completed", 30,
                    transcript="user: hello\nassistant: hi",
                )
                usage_call = next(
                    call for call in cursor.execute.call_args_list
                    if "INSERT INTO shared_service_usage" in call.args[0]
                )
                observed.append(usage_call.args[1])

        # Same shared Groq integration, but each operation and call reference
        # belongs only to the tenant whose call generated the analysis.
        self.assertEqual([11, 22], [row[0] for row in observed])
        self.assertEqual(["groq", "groq"], [row[1] for row in observed])
        self.assertEqual(["101", "202"], [row[-2] for row in observed])

    def test_callback_requested_sets_followup_required_and_date(self):
        db, cursor = _mock_db(_base_row())
        analysis = json.dumps({
            "summary": "Customer requested a callback.",
            "quick_summary": "Requested callback for Sunday.",
            "lead_score": 45, "lead_status": "callback_requested",
            "qualification": "cold", "status": "completed",
            "followup_date": "2026-08-24", "joining_date": "N/A",
            "reminder_consent": "yes",
        })
        with patch.object(groq_service, "analyze_conversation", return_value=analysis):
            call_log_service.finalize_call_log(
                db, "sid-1", "completed", 150,
                transcript="user: set me a callback for Sunday\nassistant: sure",
            )
        params = _update_params(cursor)
        # order: status, status, duration, transcript, summary, quick_summary,
        # lead_score, lead_status, qualification, followup_required,
        # followup_date, joining_date, reminder_consent, reminder_call_date,
        # status.lower(), call_sid
        self.assertEqual("callback_requested", params[7])
        self.assertEqual(True, params[9])
        self.assertEqual("2026-08-24", params[10])
        self.assertIsNone(params[11])
        self.assertEqual("yes", params[12])

    def test_followup_required_true_even_without_explicit_callback_lead_status(self):
        # A valid followup_date alone is enough — don't require lead_status
        # to exactly equal "callback_requested" too.
        db, cursor = _mock_db(_base_row())
        analysis = json.dumps({
            "summary": "s", "quick_summary": "q", "lead_score": 60,
            "lead_status": "interested", "qualification": "warm",
            "status": "completed", "followup_date": "2026-09-01",
            "joining_date": "N/A", "reminder_consent": "not_asked",
        })
        with patch.object(groq_service, "analyze_conversation", return_value=analysis):
            call_log_service.finalize_call_log(db, "sid-2", "completed", 90, transcript="user: hi\nassistant: hi")
        params = _update_params(cursor)
        self.assertTrue(params[9])
        self.assertEqual("2026-09-01", params[10])

    def test_no_callback_leaves_followup_unset(self):
        db, cursor = _mock_db(_base_row())
        analysis = json.dumps({
            "summary": "s", "quick_summary": "q", "lead_score": 10,
            "lead_status": "not_interested", "qualification": "unqualified",
            "status": "completed", "followup_date": "N/A",
            "joining_date": "N/A", "reminder_consent": "not_asked",
        })
        with patch.object(groq_service, "analyze_conversation", return_value=analysis):
            call_log_service.finalize_call_log(db, "sid-3", "completed", 30, transcript="user: no\nassistant: ok")
        params = _update_params(cursor)
        self.assertFalse(params[9])
        self.assertIsNone(params[10])
        self.assertIsNone(params[11])

    def test_joining_date_computes_reminder_call_date_one_day_before(self):
        db, cursor = _mock_db(_base_row())
        analysis = json.dumps({
            "summary": "s", "quick_summary": "q", "lead_score": 90,
            "lead_status": "interested", "qualification": "hot",
            "status": "completed", "followup_date": "N/A",
            "joining_date": "2026-09-10", "reminder_consent": "yes",
        })
        with patch.object(groq_service, "analyze_conversation", return_value=analysis):
            call_log_service.finalize_call_log(db, "sid-4", "completed", 60, transcript="user: yes\nassistant: great")
        params = _update_params(cursor)
        self.assertEqual("2026-09-10", params[11])
        self.assertEqual("2026-09-09", params[13])

    def test_invalid_date_from_llm_becomes_null_not_the_literal_string(self):
        db, cursor = _mock_db(_base_row())
        analysis = json.dumps({
            "summary": "s", "quick_summary": "q", "lead_score": 50,
            "lead_status": "callback_requested", "qualification": "cold",
            "status": "completed", "followup_date": "not-a-real-date",
            "joining_date": "N/A", "reminder_consent": "not_asked",
        })
        with patch.object(groq_service, "analyze_conversation", return_value=analysis):
            call_log_service.finalize_call_log(db, "sid-5", "completed", 45, transcript="user: hi\nassistant: hi")
        params = _update_params(cursor)
        self.assertIsNone(params[10])

    def test_reusable_summary_skips_reanalysis_and_preserves_existing_followup(self):
        # Simulates a second finalize_call_log call for the same call_sid
        # (e.g. a duplicate provider callback) after the first already
        # computed real values — those must not get wiped back to defaults.
        db, cursor = _mock_db(_base_row(
            summary="Already summarized.", quick_summary="Already summarized short.",
            call_status="completed", status="completed",
            followup_required=True, followup_date="2026-08-24",
            reminder_consent="yes",
        ))
        with patch.object(groq_service, "analyze_conversation") as analyze:
            call_log_service.finalize_call_log(db, "sid-6", "completed", 150, transcript="user: hi\nassistant: hi")
            analyze.assert_not_called()
        params = _update_params(cursor)
        self.assertEqual(True, params[9])
        self.assertEqual("2026-08-24", params[10])
        self.assertEqual("yes", params[12])


class CrmOutboxEnqueueGatingTests(unittest.TestCase):
    """Real regression: a completed call used to only reach the CRM outbox
    at all if it was inbound -- every outbound call (the AI calling a
    lead, not a lead calling in) was silently dropped before ever
    becoming a pending sync event, so CRM's "Sync Voice AI Leads" button
    correctly reported nothing to sync when in fact nothing had ever been
    queued. Both directions are real conversations worth syncing."""

    def _analysis(self):
        return json.dumps({
            "summary": "s", "quick_summary": "q", "lead_score": 50,
            "lead_status": "interested", "qualification": "warm",
            "status": "completed", "followup_date": "N/A",
            "joining_date": "N/A", "reminder_consent": "not_asked",
        })

    def test_outbound_completed_call_is_enqueued(self):
        db, cursor = _mock_db(_base_row(call_direction="outbound"))
        with patch.object(groq_service, "analyze_conversation", return_value=self._analysis()), \
             patch.object(crm_outbox_service, "enqueue_completed_call") as enqueue:
            call_log_service.finalize_call_log(db, "sid-out", "completed", 90, transcript="user: hi\nassistant: hi")
        enqueue.assert_called_once()

    def test_inbound_completed_call_is_still_enqueued(self):
        db, cursor = _mock_db(_base_row(call_direction="inbound"))
        with patch.object(groq_service, "analyze_conversation", return_value=self._analysis()), \
             patch.object(crm_outbox_service, "enqueue_completed_call") as enqueue:
            call_log_service.finalize_call_log(db, "sid-in", "completed", 90, transcript="user: hi\nassistant: hi")
        enqueue.assert_called_once()


if __name__ == "__main__":
    unittest.main()


class ExtractedLeadScoreFallbackTests(unittest.TestCase):
    """Nov 2026: customers who talked on a call still showed "unqualified"
    with no score. When the post-call analysis fails, the separate lead
    extraction pass is the backup rating -- but it was only used if the
    customer had also named a specific "requirement"."""

    def _copy_updates(self, cursor):
        return [
            call.args[1] for call in cursor.execute.call_args_list
            if "SET lead_score=%s, qualification=%s" in call.args[0]
        ]

    def _finalize(self, lead_fields):
        from app.services import lead_extraction_service
        db, cursor = _mock_db(_base_row())
        with patch.object(groq_service, "analyze_conversation", return_value="not json"), \
             patch.object(lead_extraction_service, "extract_lead_fields", return_value=lead_fields):
            call_log_service.finalize_call_log(
                db, "sid-extracted", "completed", 95,
                transcript="user: what does the course cover?\nassistant: python and django",
            )
        return cursor

    def test_successful_rating_without_requirement_fills_missing_score(self):
        cursor = self._finalize({
            "requirement": None, "lead_score": 62, "qualification": "warm", "extracted": True,
        })
        self.assertEqual([(62, "warm", 53)], self._copy_updates(cursor))

    def test_failed_extraction_default_never_overwrites_the_score(self):
        cursor = self._finalize({
            "requirement": None, "lead_score": 0, "qualification": "unqualified",
        })
        self.assertEqual([], self._copy_updates(cursor))


class ExtractLeadFieldsMarkerTests(unittest.TestCase):
    def test_success_is_marked_and_failure_default_is_not(self):
        from app.services import lead_extraction_service
        with patch.object(lead_extraction_service, "client", None), \
             patch.object(groq_service, "_chat_completion_via_openai",
                          return_value='{"lead_score": 55, "qualification": "warm"}'):
            ok = lead_extraction_service.extract_lead_fields("user: tell me more")
        self.assertTrue(ok.get("extracted"))
        self.assertEqual(("warm", 55), (ok["qualification"], ok["lead_score"]))

        with patch.object(lead_extraction_service, "client", None), \
             patch.object(groq_service, "_chat_completion_via_openai", side_effect=RuntimeError("down")):
            failed = lead_extraction_service.extract_lead_fields("user: tell me more")
        self.assertNotIn("extracted", failed)


class ThreeTierLeadTests(unittest.TestCase):
    """Nov 2026: Call History showed "Unqualified" for customers who talked.
    Every call where the customer spoke must be rated hot, warm or cold."""

    def test_analysis_unqualified_becomes_cold_when_customer_spoke(self):
        db, cursor = _mock_db(_base_row())
        analysis = json.dumps({
            "summary": "s", "quick_summary": "q", "lead_score": 10,
            "lead_status": "not_interested", "qualification": "unqualified",
            "status": "completed", "followup_date": "N/A",
            "joining_date": "N/A", "reminder_consent": "not_asked",
        })
        with patch.object(groq_service, "analyze_conversation", return_value=analysis):
            call_log_service.finalize_call_log(db, "sid-3t", "completed", 84, transcript="user: not now\nassistant: ok")
        self.assertEqual("cold", _update_params(cursor)[8])

    def test_skipped_analysis_with_column_default_is_rated(self):
        # Analysis skipped (summary reusable) and the column still holds its
        # 'unqualified' default: the stored score decides the tier.
        db, cursor = _mock_db(_base_row(
            summary="Asked about plans.", quick_summary="Asked about plans.",
            lead_score=64, qualification="unqualified",
        ))
        with patch.object(groq_service, "analyze_conversation") as analyze:
            call_log_service.finalize_call_log(db, "sid-3s", "completed", 84, transcript="user: what plans?\nassistant: two")
            analyze.assert_not_called()
        self.assertEqual("warm", _update_params(cursor)[8])

    def test_tier_rules(self):
        tier = call_log_service.three_tier_lead
        self.assertEqual("hot", tier("hot", 90, "user: yes"))
        self.assertEqual("hot", tier(None, 85, "user: yes"))
        self.assertEqual("warm", tier("unqualified", 55, "user: tell me"))
        self.assertEqual("cold", tier("unqualified", 5, "user: no"))
        self.assertEqual("cold", tier(None, None, "customer: hmm"))
        self.assertEqual("warm", tier(None, None, "user: sure", "interested"))
        # No customer words: nothing to rate.
        self.assertEqual("unqualified", tier("unqualified", None, "assistant: hello?\nuser:   "))

    def test_extraction_never_returns_unqualified_for_a_rating(self):
        from app.services import lead_extraction_service
        self.assertEqual("cold", lead_extraction_service.tier_from_score(5))
        with patch.object(lead_extraction_service, "client", None), \
             patch.object(groq_service, "_chat_completion_via_openai",
                          return_value='{"lead_score": 8, "qualification": "unqualified"}'):
            out = lead_extraction_service.extract_lead_fields("user: no thanks")
        self.assertEqual("cold", out["qualification"])

    def test_analysis_prompt_offers_only_three_tiers(self):
        self.assertNotIn('qualification "unqualified"', groq_service.ANALYSIS_PROMPT)
        self.assertIn('exactly one of "hot", "warm" or "cold"', groq_service.ANALYSIS_PROMPT)
