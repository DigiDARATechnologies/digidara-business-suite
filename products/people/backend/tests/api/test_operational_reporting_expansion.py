"""Regression tests for operational reporting expansion.

Covers (each must route to deterministic live data, never knowledge):
- Resignation reporting: "pending resignations", "show resignations"
- Attendance historical: "who is absent yesterday", "attendance summary yesterday",
  "who is late comer for this month", "monthly late report"
- Payroll employee-wise detail: "show this month payroll detailed for employee wise"

Also pins pre-existing routing so the expansion does not regress working flows.
"""
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask, g

import services.chatbot_live_data as live
from services.ai_gateway_service import AIGatewayService
from services.query_classifier import classify_query, is_knowledge_query

ALLOW_ALL = lambda perm: True  # noqa: E731
KB_FALLBACK = "couldn't find specific information"


@pytest.fixture
def current_month(monkeypatch):
    from datetime import date
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


def _mock_live_db(fetchone=None, fetchall=None):
    conn = MagicMock()
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone if fetchone is not None else {}
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    conn.cursor.return_value = cursor
    return patch("services.chatbot_live_data.get_db_connection", return_value=conn)


def _make_admin_client():
    from routes.admin_ai import admin_ai_bp
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 41
        g.user_role = "Admin"
        g.employee_id = 101
        g.permissions = {"*"}

    app.register_blueprint(admin_ai_bp, url_prefix="/api/admin-ai")
    return app.test_client()


RESIGNATION_ROW = {"employee_id": 5, "employee_name": "Resigned Person",
                   "department": "Sales", "status": "pending",
                   "applied_date": "2026-09-05", "notice_period_end_date": None}
ATTENDANCE_ROW = {"employee_id": 3, "employee_name": "Late Person",
                  "department": "Support"}
PAYROLL_ROW = {"employee_id": 4, "employee_name": "Payroll Person",
               "department": "People", "net_salary": 13000, "status": "Finalized"}
SUMMARY_ROW = {"total": 10, "present": 7, "absent": 2, "late": 1, "on_leave": 1}


# ─── Resignation reporting ──────────────────────────────────────────────────

class TestResignationReporting:
    def test_classifier_routes_resignations_operational(self):
        assert classify_query("pending resignations") == (True, "resignations")
        assert classify_query("show resignations") == (True, "resignations")
        assert classify_query("who resigned this month?") == (True, "resignations")
        assert is_knowledge_query("resignation policy")
        assert is_knowledge_query("What is the probation period?")

    def test_pending_resignations_live_intent(self, current_month):
        with _mock_live_db(fetchall=[RESIGNATION_ROW]):
            result = live.route_live_data("pending resignations", 41, ALLOW_ALL)
        assert result["intent"] == "resignation_pending"
        assert result["authorized"] is True
        assert "pending resignations" in result["response"]
        assert "Resigned Person" in result["response"]

    def test_bare_resignations_lists_pending(self, current_month):
        with _mock_live_db(fetchall=[RESIGNATION_ROW]):
            result = live.route_live_data("show resignations", 41, ALLOW_ALL)
        assert result["intent"] == "resignation_list"
        assert "Resigned Person" in result["response"]

    def test_gateway_never_falls_back_to_knowledge(self, current_month):
        with _mock_live_db(fetchall=[RESIGNATION_ROW]), \
                patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query("pending resignations", 41, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["response_mode"] == "deterministic_live_data"
        unified.return_value.handle_query.assert_not_called()

    def test_admin_endpoint_pending_resignations(self, current_month):
        client = _make_admin_client()
        with _mock_live_db(fetchall=[RESIGNATION_ROW]), \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            resp = client.post("/api/admin-ai/chat",
                               json={"message": "pending resignations"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert "pending resignations" in data["answer"]
        assert "Resigned Person" in data["answer"]
        assert KB_FALLBACK not in data["answer"]
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()


# ─── Attendance historical queries ──────────────────────────────────────────

class TestHistoricalAttendance:
    def test_classifier_attendance_periods(self):
        for message in ("who is late comer for this month", "monthly late report",
                        "who is absent yesterday", "who was absent this week?",
                        "who is absent today?", "who is late today?"):
            assert classify_query(message) == (True, "attendance"), message

    def test_late_this_month_uses_attendance_late(self, current_month):
        with _mock_live_db(fetchall=[ATTENDANCE_ROW]):
            result = live.route_live_data("who is late comer for this month", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_late"
        assert "Late Person" in result["response"]

    def test_monthly_late_report_uses_attendance_late(self, current_month):
        with _mock_live_db(fetchall=[ATTENDANCE_ROW]):
            result = live.route_live_data("monthly late report", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_late"

    def test_absent_yesterday_uses_attendance_absent(self, current_month):
        with _mock_live_db(fetchall=[ATTENDANCE_ROW]):
            result = live.route_live_data("who is absent yesterday", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_absent"

    def test_absent_this_week_uses_attendance_absent(self, current_month):
        with _mock_live_db(fetchall=[ATTENDANCE_ROW]):
            result = live.route_live_data("who was absent this week?", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_absent"

    def test_today_variants_unchanged(self, current_month):
        with _mock_live_db(fetchall=[ATTENDANCE_ROW]):
            assert live.route_live_data("who is late today?", 41, ALLOW_ALL)["intent"] == "attendance_late"
        with _mock_live_db(fetchall=[ATTENDANCE_ROW]):
            assert live.route_live_data("who is absent today?", 41, ALLOW_ALL)["intent"] == "attendance_absent"
        with _mock_live_db(fetchall=[ATTENDANCE_ROW]):
            assert live.route_live_data("who is working from home today?", 41, ALLOW_ALL)["intent"] == "attendance_wfh"

    def test_summary_header_is_period_aware(self, current_month):
        with _mock_live_db(fetchone=SUMMARY_ROW):
            result = live.route_live_data("attendance summary yesterday", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_summary"
        assert "2026-09-08 Attendance Summary" in result["response"]

    def test_summary_header_unchanged_for_today(self, current_month):
        with _mock_live_db(fetchone=SUMMARY_ROW):
            result = live.route_live_data("Today's attendance summary", 41, ALLOW_ALL)
        assert "Today's Attendance Summary" in result["response"]

    def test_gateway_never_falls_back_to_knowledge(self, current_month):
        for message in ("who is late comer for this month", "who is absent yesterday"):
            with _mock_live_db(fetchall=[ATTENDANCE_ROW]), \
                    patch("services.ai_gateway_service.get_unified_service") as unified:
                result = AIGatewayService().handle_query(message, 41, ALLOW_ALL)
            assert result["route"] == "live_data", message
            assert result["response_mode"] == "deterministic_live_data", message
            unified.return_value.handle_query.assert_not_called(), message

    def test_admin_endpoint_absent_yesterday(self, current_month):
        client = _make_admin_client()
        with _mock_live_db(fetchall=[ATTENDANCE_ROW]), \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            resp = client.post("/api/admin-ai/chat", json={"message": "who is absent yesterday"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert KB_FALLBACK not in data["answer"]
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()


# ─── Payroll employee-wise detail ───────────────────────────────────────────

class TestPayrollEmployeeWise:
    def test_classifier_routes_payroll_detail_operational(self):
        assert classify_query("show this month payroll detailed for employee wise") == (True, "payroll")
        assert classify_query("Show this month's payroll") == (True, "payroll")

    def test_employee_wise_detail_uses_records(self, current_month):
        with _mock_live_db(fetchall=[PAYROLL_ROW]):
            result = live.route_live_data(
                "show this month payroll detailed for employee wise", 41, ALLOW_ALL)
        assert result["intent"] == "payroll_detail"
        assert "payroll records for September 2026" in result["response"]
        assert "Payroll Person" in result["response"]
        assert "Finalized" in result["response"]

    def test_plain_summary_unchanged(self, current_month):
        with _mock_live_db(fetchone={"record_count": 1, "generated_count": 1,
                                     "pending_count": 0, "gross": 15000,
                                     "total_deductions": 1000, "net": 14000}):
            result = live.route_live_data("Show this month's payroll", 41, ALLOW_ALL)
        assert result["intent"] == "payroll"
        assert "Payroll Summary" in result["response"]

    def test_record_employees_unchanged(self, current_month):
        with _mock_live_db(fetchall=[PAYROLL_ROW]):
            result = live.route_live_data("which employee got salary these month?", 41, ALLOW_ALL)
        assert result["intent"] == "payroll_record_employees"

    def test_gateway_never_falls_back_to_knowledge(self, current_month):
        with _mock_live_db(fetchall=[PAYROLL_ROW]), \
                patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(
                "show this month payroll detailed for employee wise", 41, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["response_mode"] == "deterministic_live_data"
        unified.return_value.handle_query.assert_not_called()

    def test_admin_endpoint_payroll_detail(self, current_month):
        client = _make_admin_client()
        with _mock_live_db(fetchall=[PAYROLL_ROW]), \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            resp = client.post("/api/admin-ai/chat",
                               json={"message": "show this month payroll detailed for employee wise"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert "payroll records for September 2026" in data["answer"]
        assert "Payroll Person" in data["answer"]
        assert KB_FALLBACK not in data["answer"]
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()