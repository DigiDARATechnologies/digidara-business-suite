"""Live-chatbot capability regression tests.

Covers the six newly supported capability groups (approved resignations,
company profile, department listings, attendance analytics, late analytics,
department analytics). Every operational query must reach deterministic live
data - never operational_no_data, never a knowledge fallback - while existing
behavior (pins) is preserved.
"""
from datetime import date
from unittest.mock import MagicMock, patch

import pytest

import services.chatbot_live_data as live
from services.ai_gateway_service import AIGatewayService
from services.query_classifier import classify_query, is_knowledge_query

ALLOW_ALL = lambda perm: True  # noqa: E731


@pytest.fixture
def current_month(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


def _mock_live_db(fetchone=None, fetchall=None):
    conn = MagicMock()
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone if fetchone is not None else {}
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    conn.cursor.return_value = cursor
    return patch("services.chatbot_live_data.get_db_connection", return_value=conn)


RESIGNATION_ROW = {"employee_id": 5, "employee_name": "Resigned Person",
                   "department": "Sales", "status": "approved",
                   "applied_date": "2026-08-20", "notice_period_end_date": "2026-10-01"}
PROFILE_ROW = {"company_name": "DigiDARA Technologies Private Limited",
               "address": "Trichy, Tamil Nadu", "contact": "+91-90000-00000",
               "tax_id": "TIN123", "support_email": "support@corp.example",
               "shift_start": "09:00:00", "shift_end": "18:00:00"}
DEPARTMENT_ROWS = [{"department": "Sales", "total": 3},
                   {"department": "People", "total": 2}]
RANK_ROW = {"employee_id": 7, "employee_name": "Late Larry",
            "department": "Support", "days": 3, "total": 1}


# ─── Classifier coverage ────────────────────────────────────────────────────

class TestClassifierCapabilities:
    @pytest.mark.parametrize("message", [
        "approved resignation", "accepted resignation", "completed resignation",
    ])
    def test_approved_resignation_phrasings(self, message):
        assert classify_query(message) == (True, "resignations"), message

    def test_relieved_employees_is_operational(self):
        assert classify_query("relieved employees")[0] is True

    @pytest.mark.parametrize("message", [
        "company profile", "organization profile", "about company",
        "company information",
    ])
    def test_company_profile_phrasings(self, message):
        assert classify_query(message) == (True, "company"), message

    @pytest.mark.parametrize("message", [
        "available departments", "department list", "show departments",
        "department summary", "headcount by department", "employees by department",
    ])
    def test_department_phrasings(self, message):
        assert classify_query(message) == (True, "employee"), message

    @pytest.mark.parametrize("message", [
        "who is absent frequently", "frequent absentees", "highest absentee employees",
        "attendance ranking", "frequent late comers", "who is late frequently",
        "late attendance report",
    ])
    def test_attendance_analytics_phrasings(self, message):
        assert classify_query(message) == (True, "attendance"), message

    @pytest.mark.parametrize("message", [
        "company policy", "leave policy", "about our policies", "company rules",
    ])
    def test_knowledge_stays_knowledge(self, message):
        assert is_knowledge_query(message), message


# ─── Live-data handler behavior ─────────────────────────────────────────────

class TestNewHandlers:
    def test_approved_resignations(self, current_month):
        with _mock_live_db(fetchall=[RESIGNATION_ROW]):
            result = live.route_live_data("approved resignation", 41, ALLOW_ALL)
        assert result["intent"] == "resignation_approved"
        assert "approved resignations" in result["response"]
        assert "Resigned Person" in result["response"]

    def test_relieved_employees_lists_approved(self, current_month):
        with _mock_live_db(fetchall=[RESIGNATION_ROW, RESIGNATION_ROW]):
            result = live.route_live_data("relieved employees", 41, ALLOW_ALL)
        assert result["intent"] == "resignation_approved"
        assert "Resigned Person" in result["response"]
        assert result["response"].count("Resigned Person") == 1  # deduplicated

    def test_company_profile_answer(self, current_month):
        with _mock_live_db(fetchone=PROFILE_ROW):
            result = live.route_live_data("company profile", 41, ALLOW_ALL)
        assert result["intent"] == "company_profile"
        assert "DigiDARA Technologies Private Limited" in result["response"]
        assert "Trichy, Tamil Nadu" in result["response"]
        assert "09:00 - 18:00" in result["response"]

    def test_company_profile_unconfigured(self, current_month):
        with _mock_live_db(fetchone={}):
            result = live.route_live_data("about company", 41, ALLOW_ALL)
        assert "No company profile has been configured" in result["response"]

    def test_department_listing(self, current_month):
        for question in ("available departments", "department list", "show departments",
                         "department summary", "headcount by department"):
            with _mock_live_db(fetchall=DEPARTMENT_ROWS):
                result = live.route_live_data(question, 41, ALLOW_ALL)
            assert result["intent"] == "employee_departments", question
            assert "Employees by department" in result["response"], question
            assert "Sales: 3" in result["response"], question

    def test_absent_ranking(self, current_month):
        with _mock_live_db(fetchall=[RANK_ROW]):
            result = live.route_live_data("who is absent frequently", 41, ALLOW_ALL)
        assert result["intent"] == "attendance_freq_absent"
        assert "Attendance ranking" in result["response"]
        assert "Late Larry" in result["response"]
        assert "September 2026" in result["response"]

    def test_late_ranking(self, current_month):
        for question in ("frequent late comers", "who is late frequently",
                         "late attendance report"):
            with _mock_live_db(fetchall=[RANK_ROW]):
                result = live.route_live_data(question, 41, ALLOW_ALL)
            assert result["intent"] == "attendance_freq_late", question
            assert "Attendance ranking" in result["response"], question
            assert "most late employees" in result["response"], question

    def test_ranking_empty_period(self, current_month):
        with _mock_live_db(fetchall=[]):
            result = live.route_live_data("frequent absentees", 41, ALLOW_ALL)
        assert "No absent attendance records were found during September 2026" in result["response"]


# ─── Gateway: live routing, never knowledge ─────────────────────────────────

class TestGatewayCapabilities:
    @pytest.mark.parametrize("message,handler", [
        ("approved resignation", "resignation_approved"),
        ("accepted resignation", "resignation_approved"),
        ("completed resignation", "resignation_approved"),
        ("relieved employees", "resignation_approved"),
        ("company profile", "company_profile"),
        ("organization profile", "company_profile"),
        ("about company", "company_profile"),
        ("company information", "company_profile"),
        ("available departments", "employee_departments"),
        ("department list", "employee_departments"),
        ("show departments", "employee_departments"),
        ("headcount by department", "employee_departments"),
        ("employees by department", "employee_departments"),
        ("who is absent frequently", "attendance_freq_absent"),
        ("frequent absentees", "attendance_freq_absent"),
        ("highest absentee employees", "attendance_freq_absent"),
        ("attendance ranking", "attendance_freq_absent"),
        ("frequent late comers", "attendance_freq_late"),
        ("late attendance report", "attendance_freq_late"),
    ])
    def test_routes_live_never_knowledge(self, current_month, message, handler):
        with _mock_live_db(fetchone=PROFILE_ROW, fetchall=[RANK_ROW]), \
                patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(message, 41, ALLOW_ALL)
        assert result["route"] == "live_data", message
        assert result["response_mode"] == "deterministic_live_data", message
        assert result["intent"] == handler, message
        unified.return_value.handle_query.assert_not_called(), message

    @pytest.mark.parametrize("message,handler", [
        ("pending resignations", "resignation_pending"),
        ("show resignations", "resignation_list"),
        ("who is late today", "attendance_late"),
        ("who is absent today", "attendance_absent"),
        ("who is late this month", "attendance_late"),
        ("employees in finance department", "employee_department"),
    ])
    def test_existing_behavior_preserved(self, current_month, message, handler):
        with _mock_live_db(fetchone=PROFILE_ROW, fetchall=[RANK_ROW]):
            result = AIGatewayService().handle_query(message, 41, ALLOW_ALL)
        assert result["route"] == "live_data", message
        assert result["intent"] == handler, message

    @pytest.mark.parametrize("message", [
        "company policy", "leave policy", "company rules",
    ])
    def test_knowledge_queries_unchanged(self, message):
        assert is_knowledge_query(message), message