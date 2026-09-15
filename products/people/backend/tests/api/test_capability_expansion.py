"""Capability-expansion regression tests.

Every natural-language variation below must route to deterministic live data or
workflow guidance - never to operational_no_data, never to a knowledge fallback.
Includes classifiers, live-intent selection, gateway routing and workflow
guidance, plus preservation guards for knowledge questions.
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


EMP = {"employee_id": 3, "employee_name": "Test Person", "department": "Support",
       "total": 1}
RESIG = {"employee_id": 5, "employee_name": "Resigned Person", "department": "Sales",
         "status": "pending", "applied_date": "2026-09-05", "notice_period_end_date": None}
PAY = {"employee_id": 4, "employee_name": "Payroll Person", "department": "People",
       "net_salary": 13000, "status": "Finalized"}
SUMMARY = {"record_count": 2, "generated_count": 2, "pending_count": 0,
           "gross": 30000, "total_deductions": 2000, "net": 28000}


# ─── Classifier: temporal, detail-level, and report-type coverage ──────────

class TestClassifierTemporal:
    @pytest.mark.parametrize("message", [
        "show attendance", "attendance today", "what is the attendance today",
        "attendance register", "attendance in september", "day-wise attendance",
        "show my attendance", "who is present today", "who was present yesterday",
        "who checked in after 10 am today", "who came after 10:30 everyday",
        "latecomers this week",
    ])
    def test_attendance_is_operational(self, message):
        assert classify_query(message) == (True, "attendance"), message

    @pytest.mark.parametrize("message", [
        "leave this month", "leave report", "leave in september",
    ])
    def test_leave_is_operational(self, message):
        assert classify_query(message) == (True, "leave"), message

    @pytest.mark.parametrize("message", [
        "payroll in september", "payroll employee wise", "payroll per employee",
        "breakdown of payroll", "payroll employees list", "who got paid this month",
        "who was paid last month", "pending salary disbursals", "paid salary list",
        "salary disbursed this month", "total salary disbursed",
    ])
    def test_payroll_is_operational(self, message):
        # Strong payroll verbs ("got paid") classify with the generic
        # "operational" domain; live matchers resolve them to payroll handlers.
        assert classify_query(message)[0] is True, message
        assert classify_query(message)[1] in ("payroll", "operational"), message

    @pytest.mark.parametrize("message", [
        "employees in finance department", "find employee Priya", "new joiners this month",
        "who joined this month", "active employees", "inactive employees",
        "employees by department", "each department headcount", "staff list",
        "show all employees", "employee list", "employee details",
    ])
    def test_employee_is_operational(self, message):
        assert classify_query(message) == (True, "employee"), message

    @pytest.mark.parametrize("message", [
        "resignations this month", "who is serving notice", "notice period employees",
        "resignations last month",
    ])
    def test_resignation_is_operational(self, message):
        # "notice period employees" resolves to the employee domain first
        # (employee precedes resignation); live matchers still find the
        # resignation handler. All must be operational, never knowledge.
        assert classify_query(message)[0] is True, message

    @pytest.mark.parametrize("message", [
        "awaiting my approval", "approvals pending", "show approvals",
    ])
    def test_approvals_are_operational(self, message):
        assert classify_query(message) == (True, "approvals"), message

    @pytest.mark.parametrize("message", [
        "leave policy", "attendance policy", "payroll rules", "what is the probation period",
        "show announcements", "employee handbook", "how does performance review work",
        "our work timings", "resignation policy",
    ])
    def test_knowledge_stays_knowledge(self, message):
        assert is_knowledge_query(message), message


# ─── Live-data: new fallback/specific intents resolve to handlers ──────────

class TestLiveDataExpansion:
    @pytest.mark.parametrize("question,intent,needle", [
        ("show attendance", "attendance_report", "Detailed Attendance"),
        ("attendance today", "attendance_report", "Detailed Attendance"),
        ("attendance register", "attendance_report", "Detailed Attendance"),
        ("attendance in september", "attendance_report", "Detailed Attendance"),
        ("who is present today", "attendance_present", "present"),
        ("who was present yesterday", "attendance_present", "present"),
        ("latecomers this week", "attendance_late", "late"),
        ("who checked in after 10 am today", "attendance_after_time", "checked in after"),
        ("who came after 10:30 everyday", "attendance_after_time", "checked in after"),
        ("leave this month", "leave_report", "on approved leave during September 2026"),
        ("leave report", "leave_report", "on approved leave during September 2026"),
        ("leave in september", "leave_report", "on approved leave during September 2026"),
        ("awaiting my approval", "pending_approvals", "pending leave requests"),
        ("approvals pending", "pending_approvals", "pending leave requests"),
        ("show approvals", "pending_approvals", "pending leave requests"),
        ("pending salary disbursals", "payroll_pending", "payroll records are pending"),
        ("salary paid report", "payroll_paid_employees", "paid in September 2026"),
        ("paid salary list", "payroll_paid_report", "paid in September 2026"),
        ("total salary disbursed", "payroll_paid_report", "paid in September 2026"),
        ("payroll employee wise", "payroll_detail", "payroll records for September 2026"),
        ("breakdown of payroll", "payroll_detail", "payroll records for September 2026"),
        ("payroll employees list", "payroll_detail", "payroll records for September 2026"),
        ("payroll in september", "payroll_report", "September 2026 Payroll Summary"),
        ("employee list", "employee_list", "active employees"),
        ("staff list", "employee_list", "active employees"),
        ("employee details", "employee_list", "active employees"),
        ("new joiners this month", "employee_joined", "joined in September 2026"),
        ("who joined this month", "employee_joined", "joined in September 2026"),
        ("active employees", "employee_active", "active employees"),
        ("inactive employees", "employee_inactive", "inactive employees"),
        ("employees by department", "employee_departments", "Employees by department"),
        ("each department headcount", "employee_departments", "Employees by department"),
        ("employees in finance department", "employee_department", "finance"),
        ("resignations this month", "resignation_month", "resignations"),
        ("resignations last month", "resignation_month", "resignations"),
        ("who is serving notice", "resignation_notice", "serving notice"),
        ("notice period employees", "resignation_notice", "serving notice"),
    ])
    def test_new_phrasings_resolve_to_intents(self, current_month, question, intent, needle):
        if "payroll" in intent or intent in ("payroll_report", "payroll_pending",
                                             "payroll_paid_report", "payroll_detail"):
            rows_for = [PAY]
            if intent == "payroll_report":
                with _mock_live_db(fetchone=SUMMARY):
                    result = live.route_live_data(question, 41, ALLOW_ALL)
            else:
                with _mock_live_db(fetchall=rows_for):
                    result = live.route_live_data(question, 41, ALLOW_ALL)
        elif intent in ("resignation_month", "resignation_notice", "resignation_list",
                        "resignation_pending"):
            with _mock_live_db(fetchall=[RESIG]):
                result = live.route_live_data(question, 41, ALLOW_ALL)
        else:
            with _mock_live_db(fetchall=[EMP]):
                result = live.route_live_data(question, 41, ALLOW_ALL)
        assert result["intent"] == intent, question
        assert needle in result["response"], (question, result["response"])
        assert result["authorized"] is True


# ─── Gateway: every operational query routes live, never knowledge ─────────

class TestGatewayExpansion:
    @pytest.mark.parametrize("message,handler", [
        ("show attendance", "attendance_report"),
        ("who is present today", "attendance_present"),
        ("who checked in after 10 am today", "attendance_after_time"),
        ("latecomers this week", "attendance_late"),
        ("leave in september", "leave_report"),
        ("pending salary disbursals", "payroll_pending"),
        ("payroll employee wise", "payroll_detail"),
        ("payroll in september", "payroll_report"),
        ("new joiners this month", "employee_joined"),
        ("employee list", "employee_list"),
        ("employees in finance department", "employee_department"),
        ("who is serving notice", "resignation_notice"),
        ("resignations this month", "resignation_month"),
        ("awaiting my approval", "pending_approvals"),
        ("who got paid this month", "payroll_paid_employees"),
    ])
    def test_gateway_routes_live_and_never_falls_back(self, current_month, message, handler):
        with _mock_live_db(fetchone=SUMMARY, fetchall=[PAY]), \
                patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(message, 41, ALLOW_ALL)
        assert result["route"] == "live_data", message
        assert result["response_mode"] == "deterministic_live_data", message
        assert result["intent"] == handler, message
        unified.return_value.handle_query.assert_not_called(), message

    @pytest.mark.parametrize("message", [
        "who is absent today", "who is late today", "who is on leave today",
        "show leave requests", "show this month's payroll", "show leave today",
        "payroll for this month", "pending resignations",
    ])
    def test_existing_queries_still_route_live(self, current_month, message):
        with _mock_live_db(fetchone=SUMMARY, fetchall=[PAY]), \
                patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(message, 41, ALLOW_ALL)
        assert result["route"] == "live_data", message
        unified.return_value.handle_query.assert_not_called(), message


# ─── Workflow guidance expansion ────────────────────────────────────────────

class TestWorkflowExpansion:
    @pytest.mark.parametrize("question,needle", [
        ("how do I change employee information", "Employee Profiles"),
        ("how to modify employee profile", "Employee Profiles"),
        ("how to create a policy", "Open Policies"),
        ("how to publish an announcement", "Open Announcements"),
        ("how to apply for leave", "Open Leave"),
        ("how to reject a leave request", "Open Leave"),
        ("how to reset a password", "reset your password"),
        ("how to change my password", "reset your password"),
        ("how to invite a new user", "activation invite"),
        ("how to see payslips", "Salary Details"),
        ("how to submit a timesheet", "Timesheets"),
    ])
    def test_workflow_patterns_cover_new_phrasings(self, question, needle):
        result = live.route_workflow_guidance(question)
        assert result is not None, question
        assert result["intent"] == "WORKFLOW_GUIDANCE"
        assert needle in result["response"], question

    @pytest.mark.parametrize("question", [
        "how to edit employee details", "how do I generate payroll",
        "how to approve leave", "how to mark attendance",
        "how to configure integrations", "how to deactivate an employee",
    ])
    def test_existing_workflow_guidance_unchanged(self, question):
        assert live.route_workflow_guidance(question) is not None, question