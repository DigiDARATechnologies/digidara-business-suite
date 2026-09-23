"""Regression tests for P0/P1 AI gateway routing fixes.

Covers:
- Leave operational intents: "show leave today", "who is on leave today",
  "on leave today", "employees on leave", "leave status"
- Payroll/salary temporal phrasings routed to the operational payroll handler
  ("payroll for this month", "salary this month", "current payroll")
- Workflow guidance on the admin and /api/ai endpoints
  ("how to edit employee details")
- LIST_ANNOUNCEMENTS / LIST_POLICIES return complete listings without the
  per-chunk keyword filter ("show announcements" / "show policies")
- Regression guards: knowledge phrasing stays knowledge, pinned intent
  selection (leave_taken) is preserved.
"""
from contextlib import contextmanager
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask, g

import services.chatbot_live_data as live
from services.ai import UnifiedAIService
from services.ai.providers import AnnouncementsProvider, PoliciesProvider
from services.ai_gateway_service import AIGatewayService
from services.query_classifier import classify_query, is_knowledge_query

ALLOW_ALL = lambda perm: True  # noqa: E731
KB_FALLBACK = "couldn't find specific information"


# ─── Test app clients ────────────────────────────────────────────────────────

def _make_app(bp, url_prefix):
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 41
        g.user_role = "Admin"
        g.employee_id = 101
        g.permissions = {"*"}

    app.register_blueprint(bp, url_prefix=url_prefix)
    return app.test_client()


@pytest.fixture
def current_month(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


def _mock_live_db(fetchone=None, fetchall=None):
    """Patch get_db_connection inside the live-data module namespace."""
    conn = MagicMock()
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone if fetchone is not None else {}
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    conn.cursor.return_value = cursor
    return patch("services.chatbot_live_data.get_db_connection", return_value=conn)


def _mock_provider_db(module, rows):
    conn = MagicMock()
    cursor = MagicMock()
    cursor.fetchall.return_value = rows
    conn.cursor.return_value = cursor
    return patch(module + ".get_db_connection", return_value=conn)


@contextmanager
def _inject_providers(svc, providers):
    with patch.object(svc, "_providers", providers):
        yield svc


LEAVE_ON_LEAVE_ROW = {"employee_id": 103, "employee_name": "Leave Person",
                      "department": "People", "leave_type": "Casual Leave",
                      "start_date": "2026-09-09", "end_date": "2026-09-09",
                      "total_days": 1, "status": "Approved"}

PAYROLL_SUMMARY = {"record_count": 2, "generated_count": 2, "pending_count": 0,
                   "gross": 30000, "total_deductions": 2000, "net": 28000}


# ─── Task 1: leave operational intents ──────────────────────────────────────

class TestLeaveRouting:
    def test_show_leave_today_is_live_data_chatbot(self, current_month):
        from routes.chatbot import chatbot_bp
        client = _make_app(chatbot_bp, "/api/chatbot")
        with _mock_live_db(fetchall=[LEAVE_ON_LEAVE_ROW]), \
                patch("routes.chatbot._unified_service") as gateway, \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            resp = client.post("/api/chatbot/ask", json={"message": "show leave today"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert data["intent"] == "leave_today"
        assert "Leave Person" in data["response"]
        assert "on leave today" in data["response"]
        assert KB_FALLBACK not in data["response"]
        gateway.handle_query.assert_not_called()
        assistant.handle.assert_not_called()

    def test_show_leave_today_is_live_data_admin(self, current_month):
        from routes.admin_ai import admin_ai_bp
        client = _make_app(admin_ai_bp, "/api/admin-ai")
        with _mock_live_db(fetchall=[LEAVE_ON_LEAVE_ROW]), \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            resp = client.post("/api/admin-ai/chat", json={"message": "show leave today"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert data["source_type"] == "live_data"
        assert "Leave Person" in data["answer"]
        assert KB_FALLBACK not in data["answer"]
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()

    def test_leave_paraphrases_route_to_live_intents(self, current_month):
        for question, intent in (("who is on leave today", "leave_taken"),
                                 ("employees on leave", "leave_taken"),
                                 ("on leave today", "leave_approved"),
                                 ("leave today", "leave_today"),
                                 ("leave status", "leave_status"),
                                 ("leave status today", "leave_status")):
            with _mock_live_db(fetchall=[LEAVE_ON_LEAVE_ROW]):
                result = live.route_live_data(question, 41, ALLOW_ALL)
            assert result["intent"] == intent, question

    def test_leave_status_without_today_lists_pending(self, current_month):
        rows = [{"employee_id": 7, "employee_name": "Pending Person",
                 "department": "People", "leave_type": "Casual Leave",
                 "start_date": "2026-09-20", "end_date": "2026-09-21",
                 "total_days": 2, "status": "pending"}]
        with _mock_live_db(fetchall=rows):
            result = live.route_live_data("leave status", 41, ALLOW_ALL)
        assert result["intent"] == "leave_status"
        assert "pending leave requests" in result["response"]
        assert "Pending Person" in result["response"]


# ─── Task 2: payroll/salary temporal phrasings ──────────────────────────────

class TestPayrollRouting:
    def test_payroll_for_this_month_routes_to_live_data(self, current_month):
        with _mock_live_db(fetchone=PAYROLL_SUMMARY):
            result = AIGatewayService().handle_query("payroll for this month", 41, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["response_mode"] == "deterministic_live_data"
        assert "September 2026 Payroll Summary" in result["response"]

    def test_salary_this_month_is_live_data_admin(self, current_month):
        from routes.admin_ai import admin_ai_bp
        client = _make_app(admin_ai_bp, "/api/admin-ai")
        with _mock_live_db(fetchone=PAYROLL_SUMMARY), \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            resp = client.post("/api/admin-ai/chat", json={"message": "salary this month"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert "Payroll Summary" in data["answer"]
        assert data["source_type"] == "live_data"
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()

    def test_current_payroll_routes_to_live_data(self, current_month):
        with _mock_live_db(fetchone=PAYROLL_SUMMARY):
            result = AIGatewayService().handle_query("current payroll", 41, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert "Payroll Summary" in result["response"]

    def test_salary_phrasing_never_reaches_policy_provider(self, current_month):
        with _mock_live_db(fetchone=PAYROLL_SUMMARY), \
                patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query("payroll for this month", 41, ALLOW_ALL)
            assert result["route"] == "live_data"
            unified.return_value.handle_query.assert_not_called()


# ─── P0: workflow guidance on admin and /api/ai endpoints ───────────────────

class TestWorkflowGuidance:
    def test_admin_how_to_edit_employee_returns_guidance(self):
        from routes.admin_ai import admin_ai_bp
        client = _make_app(admin_ai_bp, "/api/admin-ai")
        with patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            resp = client.post("/api/admin-ai/chat",
                               json={"message": "how to edit employee details"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "workflow_guidance"
        assert "Employee Profiles" in data["answer"]
        assert data["source_name"] == "WORKFLOW_GUIDANCE"
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()

    def test_ai_endpoint_how_to_edit_employee_returns_guidance(self):
        from routes.ai import ai_bp
        client = _make_app(ai_bp, "/api/ai")
        with patch("routes.ai._ai_service") as gateway:
            resp = client.post("/api/ai/chat", json={"message": "how to edit employee details"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "workflow_guidance"
        assert "Employee Profiles" in data["answer"]
        assert data["confidence"] == 1.0
        gateway.handle_query.assert_not_called()


# ─── P0: LIST_ANNOUNCEMENTS returns all recent published ────────────────────

ANNOUNCEMENT_ROWS = [
    {"id": 1, "title": "Diwali Celebration 2026", "message": "Office closed on 8 November.",
     "urgency": "info", "status": "Published", "published_at": "2026-09-01 09:00:00",
     "created_at": "2026-08-20 09:00:00"},
    {"id": 2, "title": "Office Move Q4", "message": "We relocate to the 3rd floor.",
     "urgency": "high", "status": "Published", "published_at": None,
     "created_at": "2026-09-02 10:00:00"},
]

POLICY_ROWS = [
    {"id": 1, "title": "Leave Policy", "content": "Apply leave two days ahead.",
     "attachment_name": None, "updated_at": "2026-09-01 00:00:00"},
    {"id": 2, "title": "Attendance Policy", "content": "Working hours 9 to 6.",
     "attachment_name": None, "updated_at": "2026-09-02 00:00:00"},
    {"id": 3, "title": "Code of Conduct", "content": "Be honest and respectful.",
     "attachment_name": None, "updated_at": "2026-09-03 00:00:00"},
]


class TestAnnouncementListing:
    def test_provider_lists_all_published_without_keyword_filter(self):
        with _mock_provider_db("services.ai.providers.announcements_provider",
                               ANNOUNCEMENT_ROWS):
            result = AnnouncementsProvider().retrieve("show announcements", 41)
        text = result["chunks"][0]["text"]
        assert "Here are the latest announcements" in text
        assert "Diwali Celebration 2026" in text
        assert "Office Move Q4" in text
        assert text.index("Diwali Celebration 2026") < text.index("Office Move Q4")

    def test_unified_show_announcements_returns_multiple(self):
        svc = UnifiedAIService()
        provider = AnnouncementsProvider()
        with _mock_provider_db("services.ai.providers.announcements_provider",
                               ANNOUNCEMENT_ROWS), \
                _inject_providers(svc, {"Announcements": provider}):
            result = svc.handle_query("show announcements", 41)
        assert result["success"] is True
        assert result["intent"] == "LIST_ANNOUNCEMENTS"
        assert result["confidence"] > 0
        assert "Diwali Celebration 2026" in result["answer"]
        assert "Office Move Q4" in result["answer"]
        assert any(s["title"] == "Company Announcements" for s in result["sources"])

    def test_admin_endpoint_show_announcements_passthrough(self):
        from routes.admin_ai import admin_ai_bp
        client = _make_app(admin_ai_bp, "/api/admin-ai")
        unified = {"success": True,
                   "answer": "Here are the latest announcements:\n\n• Diwali Celebration 2026 (2026-09-01)\n• Office Move Q4 (2026-09-02)",
                   "confidence": 0.9,
                   "sources": [{"name": "Announcements", "type": "announcement",
                                "title": "Company Announcements", "metadata": {}}],
                   "intent": "LIST_ANNOUNCEMENTS", "intent_confidence": 1.0}
        with patch("routes.admin_ai._ai_service") as gateway:
            gateway.handle_query.return_value = unified
            resp = client.post("/api/admin-ai/chat", json={"message": "show announcements"})
        data = resp.json
        assert resp.status_code == 200
        assert data["source_type"] == "Announcement"
        assert "Diwali Celebration 2026" in data["answer"]
        assert "Office Move Q4" in data["answer"]


# ─── P1: LIST_POLICIES returns a complete listing ───────────────────────────

class TestPolicyListing:
    def test_provider_lists_all_published_without_keyword_filter(self):
        with _mock_provider_db("services.ai.providers.policies_provider",
                               POLICY_ROWS):
            result = PoliciesProvider().retrieve("show policies", 41)
        text = result["chunks"][0]["text"]
        assert "Here are the active company policies" in text
        assert "Leave Policy" in text
        assert "Attendance Policy" in text
        # Even a policy whose text never mentions the word "policy".
        assert "Code of Conduct" in text

    def test_unified_show_policies_lists_all(self):
        svc = UnifiedAIService()
        provider = PoliciesProvider()
        with _mock_provider_db("services.ai.providers.policies_provider",
                               POLICY_ROWS), \
                _inject_providers(svc, {"Policies": provider}):
            result = svc.handle_query("show policies", 41)
        assert result["success"] is True
        assert result["intent"] == "LIST_POLICIES"
        assert "Leave Policy" in result["answer"]
        assert "Attendance Policy" in result["answer"]
        assert "Code of Conduct" in result["answer"]
        assert any(s["title"] == "Company Policies" for s in result["sources"])


# ─── Regression guards: classifier must not regress ────────────────────────

class TestClassifierGuards:
    @pytest.mark.parametrize("message,expected", [
        ("show leave today", (True, "leave")),
        ("who is on leave today", (True, "leave")),
        ("employees on leave", (True, "leave")),
        ("leave status", (True, "leave")),
        ("payroll for this month", (True, "payroll")),
        ("salary this month", (True, "payroll")),
        ("current payroll", (True, "payroll")),
        ("show leave requests", (True, "leave")),
        ("pending leave", (True, "leave")),
    ])
    def test_operations_are_operational(self, message, expected):
        assert classify_query(message) == expected, message

    @pytest.mark.parametrize("message", [
        "leave policy", "What is the leave policy?", "What is the probation period?",
        "latest announcements", "can you share policies", "attendance policy",
        "policies on employee attendance",
    ])
    def test_knowledge_stays_knowledge(self, message):
        assert is_knowledge_query(message), message


# ─── Empty-state answers for listing questions ───────────────────────────────

class TestEmptyListingAnswers:
    """A listing question with nothing published is a definitive empty state,
    not a retrieval miss: it must be answered plainly instead of the generic
    "couldn't find specific information" fallback."""

    def test_policies_provider_reports_empty_state(self):
        with _mock_provider_db("services.ai.providers.policies_provider", []):
            result = PoliciesProvider().retrieve("show policies", 41)
        text = result["chunks"][0]["text"]
        assert "No company policies have been published yet" in text
        assert KB_FALLBACK not in text

    def test_announcements_provider_reports_empty_state(self):
        with _mock_provider_db("services.ai.providers.announcements_provider", []):
            result = AnnouncementsProvider().retrieve("show announcements", 41)
        text = result["chunks"][0]["text"]
        assert "No announcements have been published yet" in text
        assert KB_FALLBACK not in text

    def test_topic_search_without_rows_is_still_a_miss(self):
        with _mock_provider_db("services.ai.providers.policies_provider", []):
            assert PoliciesProvider().retrieve("what is the leave policy", 41) is None
        with _mock_provider_db("services.ai.providers.announcements_provider", []):
            assert AnnouncementsProvider().retrieve("announcement about holidays", 41) is None

    def test_unified_show_policies_empty_is_grounded(self):
        svc = UnifiedAIService()
        with _mock_provider_db("services.ai.providers.policies_provider", []), \
                _mock_provider_db("services.ai.providers.announcements_provider", []), \
                _inject_providers(svc, {"Policies": PoliciesProvider(),
                                        "Announcements": AnnouncementsProvider()}):
            result = svc.handle_query("show policies", 41)
        assert result["success"] is True
        assert result["confidence"] > 0
        assert "No company policies have been published yet" in result["answer"]
        assert KB_FALLBACK not in result["answer"]

    def test_chatbot_ask_show_policies_uses_empty_state_not_groq(self):
        from routes.chatbot import chatbot_bp
        client = _make_app(chatbot_bp, "/api/chatbot")
        svc = UnifiedAIService()
        with _mock_provider_db("services.ai.providers.policies_provider", []), \
                _mock_provider_db("services.ai.providers.announcements_provider", []), \
                _inject_providers(svc, {"Policies": PoliciesProvider(),
                                        "Announcements": AnnouncementsProvider()}), \
                patch("routes.chatbot._unified_service", svc), \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            resp = client.post("/api/chatbot/ask", json={"message": "show policies"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "unified_rag"
        assert "No company policies have been published yet" in data["response"]
        assert KB_FALLBACK not in data["response"]
        assistant.handle.assert_not_called()

    def test_admin_legacy_service_reports_empty_state(self):
        from services.admin_ai_chat_service import AdminAIChatService
        with _mock_provider_db("services.admin_ai_chat_service", []):
            policies = AdminAIChatService.list_all_policies(41)
            announcements = AdminAIChatService.list_all_announcements(41)
        assert policies is not None
        assert "No company policies have been published yet" in policies["answer"]
        assert policies["source_type"] == AdminAIChatService.SOURCE_POLICY
        assert announcements is not None
        assert "No announcements have been published yet" in announcements["answer"]
        assert announcements["source_type"] == AdminAIChatService.SOURCE_ANNOUNCEMENT


# ─── Dashboard phrasings that previously fell through to the AI-SQL refusal ──

class _AnyRow(dict):
    """Row stub: any column access returns 0 so count queries never KeyError."""

    def __getitem__(self, key):
        return self.get(key, 0)


class TestDashboardPhrasings:
    """`give me today's hr summary` and `what needs my attention today` are
    natural phrasings of supported dashboard capabilities. They used to be
    classified by the LLM alone (intent=DATABASE_QUERY) and answered with
    "Live HR database questions are temporarily disabled ..."."""

    @pytest.mark.parametrize("message", [
        "give me today's hr summary",
        "what needs my attention today",
        "what needs attention today",
        "show me the hr dashboard",
    ])
    def test_classifier_treats_dashboard_phrasings_as_operational(self, message):
        assert classify_query(message)[0] is True

    @pytest.mark.parametrize("message,expected_intent", [
        ("what needs my attention today", "hr_alerts"),
        ("what needs attention today", "hr_alerts"),
        ("give me today's hr summary", "workforce_summary"),
        ("show me the hr dashboard", "hr_dashboard"),
    ])
    def test_route_live_data_answers_dashboard_phrasings(self, monkeypatch, message, expected_intent):
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 3))
        monkeypatch.setattr(live, "get_company_holiday", lambda value: None)
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: _AnyRow() if one else [])
        result = live.route_live_data(message, 41, ALLOW_ALL)
        assert result is not None
        assert result["intent"] == expected_intent
        assert result["authorized"] is True


# ─── Span questions, notice-period listing and empty-state wording ──────────

class TestSpanAndListingPhrasings:
    @pytest.mark.parametrize("message", [
        "who is on late for last 10 days",
        "who is on late for last ten days",
    ])
    def test_late_over_last_n_days_is_answered(self, monkeypatch, message):
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        rows = [{"employee_name": "Late Person", "department": "AI", "days": 3}]
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: {} if one else rows)
        result = live.route_live_data(message, 41, ALLOW_ALL)
        assert result["intent"] == "attendance_late_days"
        assert "Late Person" in result["response"]
        assert "the last 10 days" in result["response"]
        assert KB_FALLBACK not in result["response"]

    def test_late_over_span_is_not_a_single_date_lookup(self, monkeypatch):
        """A span question must not fall into attendance_late's single-date handler."""
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: {} if one else [])
        result = live.route_live_data("who is on late for last 10 days", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_late_days"
        assert "No employees were late during the last 10 days" in result["response"]

    @pytest.mark.parametrize("message", [
        "show notice period",
        "show currently in notice period employee",
    ])
    def test_notice_period_listing(self, monkeypatch, message):
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: {} if one else [])
        result = live.route_live_data(message, 41, ALLOW_ALL)
        assert result["intent"] == "resignation_notice"
        assert result["response"] == "No serving notice found."

    def test_notice_period_definition_is_not_a_listing(self):
        """`what is the notice period` must not be answered as a notice listing."""
        result = live.route_live_data("what is the notice period", 41, ALLOW_ALL)
        assert result is None or result["intent"] != "resignation_notice"

    def test_leave_today_empty_state_reads_naturally(self, monkeypatch):
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: {} if one else [])
        result = live.route_live_data("who is on leave today", 41, ALLOW_ALL)
        assert result["response"] == "No employees are on leave today."


# ─── Glued compounds and the named attendance summary ──────────────────────

class TestGluedCompoundPhrasings:
    @pytest.mark.parametrize("glued,spaced", [
        ("who is onleave today", "who is on leave today"),
        ("who is serving noticeperiod", "who is serving notice period"),
    ])
    def test_glued_compound_classifies_like_spaced_form(self, glued, spaced):
        assert classify_query(glued) == classify_query(spaced)
        assert classify_query(glued)[0] is True

    @pytest.mark.parametrize("glued,intent,answer", [
        ("who is onleave today", "leave_taken", "No employees are on leave today."),
        ("who is serving noticeperiod", "resignation_notice", "No serving notice found."),
    ])
    def test_glued_compound_routes_to_live_data(self, monkeypatch, glued, intent, answer):
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: {} if one else [])
        result = live.route_live_data(glued, 41, ALLOW_ALL)
        assert result["intent"] == intent
        assert result["response"] == answer
        assert KB_FALLBACK not in result["response"]


class TestAttendanceSummaryIncludesNames:
    def test_summary_lists_employees_per_status(self, monkeypatch):
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        monkeypatch.setattr(live, "get_company_holiday", lambda value: None)
        counts = {"total": 2, "present": 1, "absent": 1, "late": 0, "on_leave": 0}
        state_rows = {
            "present": [{"employee_name": "Ann Present", "department": "AI"}],
            "absent": [{"employee_name": "Bob Absent", "department": "AI"}],
            "late": [],
            "leave": [],
        }
        order = iter(("present", "absent", "late", "leave"))

        def fake_query(sql, params, one=False):
            if one:
                return counts
            return state_rows[next(order)]

        monkeypatch.setattr(live, "_query", fake_query)
        result = live.route_live_data("show today's attendance summary", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_summary"
        response = result["response"]
        assert "Employees: 2" in response
        assert "Present (1):" in response and "Ann Present" in response
        assert "Absent (1):" in response and "Bob Absent" in response
        assert "Late (0):" in response
        assert "On leave (0):" in response
        assert "• None" in response

    def test_workforce_digest_summary_stays_compact(self, monkeypatch):
        """workforce_summary reuses attendance('summary'); the digest must keep
        counts only, without the per-status name sections."""
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        monkeypatch.setattr(live, "get_company_holiday", lambda value: None)

        def fail_row_queries(sql, params, one=False):
            if one:
                return {"total": 2, "present": 1, "absent": 1, "late": 0, "on_leave": 0}
            raise AssertionError("compact summary must not query name rows")

        monkeypatch.setattr(live, "_query", fail_row_queries)
        response = live.attendance("summary", "today", 41)
        assert "Employees: 2" in response
        assert "Present (1):" not in response


# ─── Singular listings, span attendance and the resignation funnel ─────────

class TestLaterCapabilityPhrasings:
    @pytest.mark.parametrize("message,intent", [
        ("show inactive employee", "employee_inactive"),
        ("show the inactive employees", "employee_inactive"),
        ("show active employee", "employee_active"),
    ])
    def test_singular_and_plural_employee_listings(self, monkeypatch, message, intent):
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: {} if one else [])
        assert live.route_live_data(message, 41, ALLOW_ALL)["intent"] == intent

    @pytest.mark.parametrize("message,intent,noun", [
        ("who is on absent for last 10 days", "attendance_absent_days", "absent"),
        ("who is on absent on last 10 days", "attendance_absent_days", "absent"),
        ("who is on present for last 10 days", "attendance_present_days", "present"),
        ("who is on late for last 10 days", "attendance_late_days", "late"),
    ])
    def test_span_attendance_empty_states(self, monkeypatch, message, intent, noun):
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: {} if one else [])
        result = live.route_live_data(message, 41, ALLOW_ALL)
        assert result["intent"] == intent
        assert f"No employees were {noun} during the last 10 days" in result["response"]

    def test_absence_span_skips_holidays_and_weekly_off(self, monkeypatch):
        """A declared holiday is skipped and the weekly-off filter is applied, so
        a weekend or holiday never reads as an absence."""
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        calls = []

        def fake_query(sql, params, one=False):
            calls.append((sql, params))
            return [{"employee_name": "Absent Person", "department": "AI"}]

        monkeypatch.setattr(live, "_query", fake_query)
        result = live.route_live_data("who is on absent for last 10 days", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_absent_days"
        assert "Absent Person" in result["response"]
        # 2026-09-14 is a declared company holiday, so 9 of the 10 days are queried.
        assert len(calls) == 9
        assert all("weekly_off" in sql for sql, _ in calls)
        assert "sunday" in {params[-1] for _, params in calls}

    def test_resignation_status_routes_to_the_funnel(self, monkeypatch):
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: {
            "pending_count": 2, "approved_count": 1, "rejected_count": 0, "applied_month": 3,
        } if one else [])
        result = live.route_live_data("show the resignation status", 41, ALLOW_ALL)
        assert result["intent"] == "resignation_status"
        assert "Pending: 2" in result["response"]
        assert "Approved: 1" in result["response"]
