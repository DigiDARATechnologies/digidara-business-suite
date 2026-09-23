from datetime import date

import services.chatbot_live_data as live


ALLOW_ALL = lambda permission: True


def test_date_parser_ranges():
    today = date(2026, 9, 3)
    assert live.parse_period("today", today)["start"] == today
    assert live.parse_period("yesterday", today)["start"] == date(2026, 9, 2)
    assert live.parse_period("this week", today)["start"] == date(2026, 8, 31)
    assert live.parse_period("last week", today)["start"] == date(2026, 8, 24)
    assert live.parse_period("last month", today)["month"] == "2026-08"
    assert live.parse_period("August 2026", today)["month"] == "2026-08"


def test_live_prompt_registry_and_workflow_precedence(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 3))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)
    monkeypatch.setattr(live, "_query", lambda sql, params, one=False: ({"total": 0, "present": 0, "absent": 0, "late": 0, "on_leave": 0} if one else []))
    assert live.route_live_data("Today's attendance summary", 7, ALLOW_ALL)["intent"] == "attendance_summary"
    assert live.route_live_data("show today attendance", 7, ALLOW_ALL)["intent"] == "attendance_detailed"
    assert live.route_live_data("show today attendance detaily who is present,absent,leave", 7, ALLOW_ALL)["intent"] == "attendance_detailed"
    assert live.route_live_data("who are all WFH today?", 7, ALLOW_ALL)["intent"] == "attendance_wfh"
    assert live.route_live_data("who is working from home today?", 7, ALLOW_ALL)["intent"] == "attendance_wfh"
    assert live.route_live_data("How many employees do we have?", 7, ALLOW_ALL)["intent"] == "employee_count"
    assert live.route_live_data("How do I generate payroll?", 7, ALLOW_ALL) is None
    assert live.route_workflow_guidance("How do I generate payroll?")["intent"] == "WORKFLOW_GUIDANCE"
    assert live.route_workflow_guidance("How do I approve leave?")["intent"] == "WORKFLOW_GUIDANCE"
    assert live.route_workflow_guidance("How do I add an employee?")["intent"] == "WORKFLOW_GUIDANCE"


def test_permission_denial_is_terminal():
    result = live.route_live_data("Show this month's payroll", 7, lambda permission: False)
    assert result["authorized"] is False
    assert "permission" in result["response"].lower()


def test_registry_covers_requested_domains():
    domains = {intent.domain for intent in live.LIVE_DATA_INTENTS}
    assert {"attendance", "employees", "leave", "payroll", "dashboard", "resignation"} <= domains


def test_date_parser_tolerates_month_typos():
    today = date(2026, 9, 3)
    # A misspelled month must resolve to that month. Previously it fell through
    # to the current month, so "payroll for augest 2026" silently answered
    # September payroll.
    assert live.parse_period("payroll for augest 2026", today)["month"] == "2026-08"
    assert live.parse_period("augest 2026", today)["label"] == "August 2026"
    assert live._has_date_period("who was late in augest") is True

    # Ordinary words and supported exact periods keep their behaviour.
    assert live.parse_period("how many employees joined", today)["month"] == "2026-09"
    assert live.parse_period("show attendance yesterday", today)["start"] == date(2026, 9, 2)
    assert live.parse_period("August 2026", today)["month"] == "2026-08"
    assert live._has_date_period("show attendance summary") is False

