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
        assert "15.50" in result["response"]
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
