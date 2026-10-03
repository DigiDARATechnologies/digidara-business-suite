"""Employee chatbot self-service and deterministic holiday regressions."""
from datetime import date

from flask import g

from services import chatbot_live_data as live
from services.query_classifier import classify_query


SELF_ONLY = lambda permission: permission == "employee.self.read"  # noqa: E731


def _employee_context(context_app):
    context = context_app.test_request_context()
    context.push()
    g.employee_id = 101
    g.tenant_id = 41
    return context


def test_employee_can_read_own_attendance(context_app, monkeypatch):
    context = _employee_context(context_app)
    try:
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 26))
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: [
            {"status": "Present", "total_hours": 8},
            {"status": "Late", "total_hours": 7.5},
        ])
        result = live.route_live_data("What is my attendance this month?", 41, SELF_ONLY)
        assert result["authorized"] is True
        assert result["intent"] == "own_attendance"
        assert "2 recorded days" in result["response"]
        assert "15h 30m" in result["response"]
        assert "15.50 decimal hours" in result["response"]
    finally:
        context.pop()


def test_employee_working_hours_uses_attendance_and_human_duration(context_app, monkeypatch):
    context = _employee_context(context_app)
    try:
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 10, 3))
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: [
            {"status": "Late", "total_hours": 0.92},
        ])
        for question in (
            "What are my working hours today?",
            "How many hours did I work today?",
            "Total hours I worked today",
        ):
            assert classify_query(question) == (True, "attendance")
            result = live.route_live_data(question, 41, SELF_ONLY)
            assert result["intent"] == "own_attendance", question
            assert "0h 55m" in result["response"], question
            assert "0.92 decimal hours" in result["response"], question
    finally:
        context.pop()


def test_employee_leave_question_is_scoped_to_authenticated_employee(context_app, monkeypatch):
    context = _employee_context(context_app)
    captured = {}
    try:
        monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 26))

        def fake_query(sql, params, one=False):
            captured["sql"], captured["params"] = sql, params
            return {"approved_days": 2, "approved_requests": 1}

        monkeypatch.setattr(live, "_query", fake_query)
        result = live.route_live_data("How many casual leaves do I have left?", 41, SELF_ONLY)
        assert result["authorized"] is True
        assert result["intent"] == "own_leave_balance"
        assert captured["params"][:2] == (41, 101)
        assert captured["params"][-1] == "%casual%"
        assert "approved casual leave usage" in result["response"].lower()
        assert "does not yet store leave entitlements" in result["response"]
    finally:
        context.pop()


def test_next_holiday_is_live_data_for_employee(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 26))
    monkeypatch.setattr(live, "get_company_holidays", lambda start: [
        {"name": "Gandhi Jayanti", "date": date(2026, 10, 2)}
    ])
    assert classify_query("When is the next holiday?") == (True, "holidays")
    result = live.route_live_data("When is the next holiday?", 41, SELF_ONLY)
    assert result["intent"] == "next_holiday"
    assert "Friday, 02 October 2026" in result["response"]


def test_other_people_attendance_still_requires_admin_permission():
    result = live.route_live_data("Show today's attendance summary", 41, SELF_ONLY)
    assert result["intent"] == "attendance_summary"
    assert result["authorized"] is False


def test_employee_pending_tasks_are_live_and_identity_scoped(context_app, monkeypatch):
    context = _employee_context(context_app)
    captured = {}
    try:
        def fake_query(sql, params, one=False):
            captured["sql"], captured["params"] = sql, params
            return [{"task_title": "Submit report", "deadline": date(2026, 9, 30), "status": "pending"}]

        monkeypatch.setattr(live, "_query", fake_query)
        result = live.route_live_data("What are my pending tasks?", 41, SELF_ONLY)
        assert result["intent"] == "own_tasks"
        assert result["authorized"] is True
        assert captured["params"] == (41, 101)
        assert "LOWER(TRIM(status))='pending'" in captured["sql"]
        assert "Submit report" in result["response"]
    finally:
        context.pop()


def test_employee_workflow_questions_use_real_page_names():
    cases = {
        "How do I apply for leave?": "Leave & Approvals",
        "How do I check my salary?": "Salary Details",
        "How do I apply for resignation?": "Submit Resignation",
        "How do I update my profile?": "My Profile",
    }
    for question, page_name in cases.items():
        result = live.route_workflow_guidance(question)
        assert result is not None, question
        assert page_name in result["response"], question


def test_admin_workflow_questions_do_not_return_employee_instructions():
    cases = {
        "How do I apply for leave?": "Approvals",
        "How do I check my salary?": "Salary Paid History",
        "How do I apply for resignation?": "As an administrator",
        "How do I update my profile?": "profile menu",
    }
    for question, expected in cases.items():
        result = live.route_workflow_guidance(question, audience="admin")
        assert result is not None, question
        assert expected in result["response"], question


def test_admin_personal_task_question_routes_to_admin_activities(context_app):
    context = _employee_context(context_app)
    try:
        g.user_role = "Admin"
        result = live.route_live_data("What are my pending tasks?", 41, lambda permission: True)
        assert result["intent"] == "own_tasks"
        assert "Open Activities" in result["response"]
    finally:
        context.pop()
