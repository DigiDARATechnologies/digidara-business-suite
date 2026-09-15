"""Phase 3B workforce analytics regression tests.

New operational capabilities (each must route to deterministic live data -
never operational_no_data, never a knowledge fallback):
- Attendance: most absent / least absent / most punctual / most late employees,
  attendance ranking, attendance trend, attendance report
- Leave: highest leave count, leave ranking, leave trend, leave summary,
  department leave report, upcoming leaves
- Employees: new joiners this month, headcount growth, active/inactive
  employees, employee distribution, department headcount, workforce summary

Also pins pre-existing routing (attendance_freq_absent, employee_departments,
leave_report, employee_joined, ...) so the expansion does not regress.
"""
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask, g

import services.chatbot_live_data as live
from services.ai_gateway_service import AIGatewayService
from services.query_classifier import classify_query

ALLOW_ALL = lambda perm: True  # noqa: E731
NO_PERMS = lambda perm: False  # noqa: E731

TENANT = 41
OTHER_TENANT = 77


@pytest.fixture
def current_month(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


RANK_ROWS = [
    {"employee_id": 1, "employee_name": "Employee A", "department": "Engineering",
     "days": 5, "recorded_days": 20, "requests": 2, "total_days": 6},
    {"employee_id": 2, "employee_name": "Employee B", "department": "Support",
     "days": 3, "recorded_days": 18, "requests": 1, "total_days": 2},
]
TREND_ROWS = [{"month": "2026-09", "present": 180, "absent": 9, "late": 6,
               "requests": 4, "total_days": 11}]
EMP_ROWS = [{"employee_id": 3, "employee_name": "New Person", "department": "Sales",
             "designation": "Associate", "joining_date": "2026-09-02", "joiners": 2,
             "total": 25, "month": "2026-09"}]
DEPT_ROWS = [{"department": "Engineering", "total": 12, "records": 2, "requests": 2,
              "total_days": 8, "days": 4, "net_salary": 50000}]
SUMMARY_ROW = {"total": 25, "present": 18, "absent": 4, "late": 2, "on_leave": 1}


def fake_workforce_db(sql, params, one=False):
    if one:
        return {"total": 25, "present": 18, "absent": 4, "late": 2, "on_leave": 1,
                "record_count": 2, "generated_count": 2, "pending_count": 0,
                "gross": 30000, "total_deductions": 2000, "net": 28000}
    if "FROM attendance" in sql:
        return [dict(r) for r in TREND_ROWS] if "DATE_FORMAT" in sql else [dict(r) for r in RANK_ROWS]
    if "FROM leave_requests" in sql:
        if "COALESCE(NULLIF" in sql:  # department grouping
            return [dict(r) for r in DEPT_ROWS]
        return [dict(r) for r in TREND_ROWS] if "DATE_FORMAT" in sql else [dict(r) for r in RANK_ROWS]
    if "FROM employees" in sql:
        if "DATE_FORMAT" in sql:  # monthly joiner buckets
            return [{"month": "2026-09", "joiners": 2}]
        if "GROUP BY" in sql:
            return [dict(r) for r in DEPT_ROWS]
        return [dict(r) for r in EMP_ROWS]
    return []


@pytest.fixture
def workforce_db(monkeypatch):
    monkeypatch.setattr(live, "_query", fake_workforce_db)


# ─── Classifier: workforce analytics vocabulary is operational ──────────────

class TestClassifier:
    @pytest.mark.parametrize("message,domain", [
        ("who is absent most frequently", "attendance"),
        ("most absent employees", "attendance"),
        ("least absent employees", "attendance"),
        ("most punctual employees", "employee"),
        ("most late employees", "attendance"),
        ("attendance ranking", "attendance"),
        ("attendance trend", "attendance"),
        ("attendance report", "attendance"),
        ("employees with highest leave count", "leave"),
        ("leave ranking", "leave"),
        ("leave trend", "leave"),
        ("department leave report", "leave"),
        ("upcoming leaves", "leave"),
        ("new joiners this month", "employee"),
        ("headcount growth", "employee"),
        ("active employees", "employee"),
        ("inactive employees", "employee"),
        ("employee distribution", "employee"),
        ("department headcount", "employee"),
        ("workforce summary", "employee"),
    ])
    def test_workforce_analytics_is_operational(self, message, domain):
        assert classify_query(message) == (True, domain), message

    @pytest.mark.parametrize("message", [
        "leave policy", "attendance policy", "employee handbook",
        "headcount planning policy",
    ])
    def test_knowledge_stays_knowledge(self, message):
        assert not classify_query(message)[0], message


# ─── Attendance analytics handlers ──────────────────────────────────────────

class TestAttendanceAnalytics:
    @pytest.mark.parametrize("question", [
        "who is absent most frequently", "most absent employees", "attendance ranking",
    ])
    def test_most_absent_ranking(self, current_month, workforce_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_freq_absent", question
        assert "Attendance ranking - most absent employees during September 2026:" \
            in result["response"], question
        assert "1. Employee A (Engineering) - 5 days" in result["response"]

    @pytest.mark.parametrize("question", ["most late employees", "frequent late comers"])
    def test_most_late_ranking(self, current_month, workforce_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_freq_late", question
        assert "Attendance ranking - most late employees during September 2026:" \
            in result["response"], question

    def test_least_absent(self, current_month, workforce_db):
        result = live.route_live_data("least absent employees", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_ranking_least"
        assert "Employees with the fewest absences during September 2026:" in result["response"]
        assert "1. Employee A (Engineering) - 5 absences" in result["response"]
        assert "2. Employee B (Support) - 3 absences" in result["response"]

    def test_most_punctual(self, current_month, workforce_db):
        result = live.route_live_data("most punctual employees", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_ranking_least"
        assert "Most punctual employees during September 2026:" in result["response"]
        assert "1. Employee A (Engineering) - 5 late days" in result["response"]

    def test_least_late(self, current_month, workforce_db):
        result = live.route_live_data("least late employees", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_ranking_least"
        assert "Employees with the fewest late days during September 2026:" in result["response"]

    def test_attendance_trend(self, current_month, workforce_db):
        result = live.route_live_data("attendance trend", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_trend"
        assert "Attendance trend (last 6 months):" in result["response"]
        assert "• September 2026: 180 present, 9 absent, 6 late" in result["response"]

    def test_attendance_report_still_detailed(self, current_month, workforce_db):
        result = live.route_live_data("attendance report", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_report"
        assert "Detailed Attendance" in result["response"]


# ─── Leave analytics handlers ───────────────────────────────────────────────

class TestLeaveAnalytics:
    @pytest.mark.parametrize("question", [
        "employees with highest leave count", "leave ranking",
    ])
    def test_leave_ranking(self, current_month, workforce_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_ranking", question
        response = result["response"]
        assert "Leave ranking - highest leave count during September 2026:" in response
        assert "1. Employee A (Engineering) - 6 days across 2 requests" in response
        assert "2. Employee B (Support) - 2 days across 1 request" in response

    def test_leave_trend(self, current_month, workforce_db):
        result = live.route_live_data("leave trend", TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_trend"
        assert "Leave trend - approved leave days per month (last 6 months):" \
            in result["response"]
        assert "• September 2026: 11 days across 4 requests" in result["response"]

    @pytest.mark.parametrize("question", ["department leave report", "leave by department"])
    def test_department_leave_report(self, current_month, workforce_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_department_report", question
        response = result["response"]
        assert "Department leave report for September 2026:" in response
        assert "• Engineering: 8 days across 2 requests" in response

    def test_upcoming_leaves(self, current_month, workforce_db):
        result = live.route_live_data("upcoming leaves", TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_upcoming"
        assert "upcoming approved leaves" in result["response"]

    def test_leave_summary_pinned(self, current_month, workforce_db):
        result = live.route_live_data("leave summary", TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_summary"
        assert "on approved leave during September 2026" in result["response"]


# ─── Employee analytics handlers ────────────────────────────────────────────

class TestEmployeeAnalytics:
    @pytest.mark.parametrize("question,needle", [
        ("new joiners this month", "joined in September 2026"),
        ("who joined this month", "joined in September 2026"),
    ])
    def test_new_joiners_pinned(self, current_month, workforce_db, question, needle):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "employee_joined", question
        assert needle in result["response"]

    def test_headcount_growth(self, current_month, workforce_db):
        result = live.route_live_data("headcount growth", TENANT, ALLOW_ALL)
        assert result["intent"] == "employee_headcount_growth"
        response = result["response"]
        assert "Headcount growth (last 6 months):" in response
        assert "• September 2026: 2 new joiners" in response
        assert "Current headcount: 25 active/non-terminated employees." in response

    def test_employee_distribution(self, current_month, workforce_db):
        result = live.route_live_data("employee distribution", TENANT, ALLOW_ALL)
        assert result["intent"] == "employee_distribution"
        assert "Employees by department:" in result["response"]

    @pytest.mark.parametrize("question", [
        "department headcount", "employees by department", "headcount by department",
        "each department headcount",
    ])
    def test_department_headcount_pinned(self, current_month, workforce_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "employee_departments", question
        assert "Employees by department:" in result["response"]

    def test_active_inactive_pinned(self, current_month, workforce_db):
        assert live.route_live_data("active employees", TENANT, ALLOW_ALL)["intent"] \
            == "employee_active"
        assert live.route_live_data("inactive employees", TENANT, ALLOW_ALL)["intent"] \
            == "employee_inactive"

    def test_workforce_summary_pinned(self, current_month, workforce_db):
        result = live.route_live_data("workforce summary", TENANT, ALLOW_ALL)
        assert result["intent"] == "workforce_summary"
        assert "Attendance Summary" in result["response"]


# ─── Tenant isolation: every new workforce query is tenant-scoped ───────────

class TestTenantIsolation:
    def test_all_new_workforce_queries_are_tenant_scoped(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params))
            return fake_workforce_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        for question in ("most absent employees", "least absent employees",
                         "most punctual employees", "attendance trend",
                         "employees with highest leave count", "leave trend",
                         "department leave report", "upcoming leaves",
                         "headcount growth", "employee distribution"):
            calls.clear()
            live.route_live_data(question, TENANT, ALLOW_ALL)
            assert calls, question
            for sql, params in calls:
                assert "tenant_id=%s" in sql, (question, sql)
                assert TENANT in params, (question, sql, params)

    def test_other_tenant_id_is_used_verbatim(self, current_month, monkeypatch):
        seen = []

        def recording_query(sql, params, one=False):
            seen.append(params)
            return fake_workforce_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("most punctual employees", OTHER_TENANT, ALLOW_ALL)
        live.route_live_data("leave ranking", OTHER_TENANT, ALLOW_ALL)
        assert seen and all(OTHER_TENANT in params for params in seen)


# ─── Gateway routing: operational workforce never reaches RAG ───────────────

class TestGatewayRouting:
    @pytest.mark.parametrize("message,intent", [
        ("most absent employees", "attendance_freq_absent"),
        ("least absent employees", "attendance_ranking_least"),
        ("most punctual employees", "attendance_ranking_least"),
        ("most late employees", "attendance_freq_late"),
        ("attendance trend", "attendance_trend"),
        ("employees with highest leave count", "leave_ranking"),
        ("leave ranking", "leave_ranking"),
        ("leave trend", "leave_trend"),
        ("department leave report", "leave_department_report"),
        ("upcoming leaves", "leave_upcoming"),
        ("headcount growth", "employee_headcount_growth"),
        ("employee distribution", "employee_distribution"),
    ])
    def test_routes_live_and_never_falls_back(self, current_month, workforce_db,
                                              message, intent):
        with patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(message, TENANT, ALLOW_ALL)
        assert result["route"] == "live_data", message
        assert result["response_mode"] == "deterministic_live_data", message
        assert result["intent"] == intent, message
        unified.return_value.handle_query.assert_not_called(), message


# ─── Permission model: existing gates reused ────────────────────────────────

class TestPermissions:
    @pytest.mark.parametrize("question", [
        "most punctual employees", "leave ranking", "headcount growth",
    ])
    def test_no_permission_denies_without_querying(self, current_month, monkeypatch, question):
        monkeypatch.setattr(
            live, "_query", lambda *a, **k: pytest.fail("query entered without permission"))
        result = live.route_live_data(question, TENANT, NO_PERMS)
        assert result["authorized"] is False, question
        assert "permission" in result["response"].lower()

    def test_reports_read_grants_analytics_access(self, current_month, workforce_db):
        reports_only = lambda p: p == "reports.read"  # noqa: E731
        for question in ("most punctual employees", "leave ranking", "headcount growth"):
            result = live.route_live_data(question, TENANT, reports_only)
            assert result["authorized"] is True, question


# ─── Pinned behaviors: pre-existing routing unchanged ───────────────────────

class TestPinnedBehaviorPreserved:
    @pytest.mark.parametrize("question,intent", [
        ("show attendance", "attendance_report"),
        ("who is absent today", "attendance_absent"),
        ("who is present today", "attendance_present"),
        ("frequent absentees", "attendance_freq_absent"),
        ("highest absentee employees", "attendance_freq_absent"),
        ("latecomers this week", "attendance_late"),
        ("leave this month", "leave_report"),
        ("who took leave this month?", "leave_taken"),
        ("who is on leave today?", "leave_taken"),
        ("employees on leave this month", "leave_taken"),
        ("leave balance", "leave_balance"),
        ("pending leave", "leave_pending"),
        ("show leave requests", "leave_requests"),
        ("awaiting my approval", "pending_approvals"),
        ("new joiners this month", "employee_joined"),
        ("employees in finance department", "employee_department"),
        ("employee list", "employee_list"),
        ("resignations this month", "resignation_month"),
    ])
    def test_existing_intents_unchanged(self, current_month, workforce_db,
                                        question, intent):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == intent, question
