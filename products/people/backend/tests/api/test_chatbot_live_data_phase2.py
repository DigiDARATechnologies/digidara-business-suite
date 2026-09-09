from datetime import date

import pytest

from services import chatbot_live_data as live


ALLOW_ALL = lambda permission: True


@pytest.fixture
def current_month(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


def fake_query(sql, params, one=False):
    if one:
        return {"record_count": 1, "generated_count": 1, "pending_count": 0,
                "gross": 15000, "total_deductions": 1000, "net": 14000}
    if "FROM payments" in sql:
        return [{"employee_id": 101, "employee_name": "Paid Person", "department": "Finance", "net_salary": 14000}]
    if "FROM payroll p" in sql:
        return [{"employee_id": 102, "employee_name": "Payroll Person", "department": "People", "net_salary": 13000, "status": "Finalized"}]
    if "FROM leave_requests" in sql:
        return [{"employee_id": 103, "employee_name": "Leave Person", "department": "People", "total_days": 2},
                {"employee_id": 103, "employee_name": "Leave Person", "department": "People", "total_days": 1}]
    if "FROM resignation_requests" in sql:
        return [{"employee_id": 104, "employee_name": "Resigned Person", "department": "Sales"},
                {"employee_id": 104, "employee_name": "Resigned Person", "department": "Sales"}]
    if "FROM (SELECT ec.employee_id" in sql:
        return [{"employee_id": 105, "employee_name": "Late Person", "department": "Support", "recorded_days": 3}]
    return [{"employee_id": 106, "employee_name": "WFH Person", "department": "Engineering"}]


@pytest.mark.parametrize(
    "question,intent,needle",
    [
        ("Show this month's payroll", "payroll", "Payroll Summary"),
        ("which employee got salary these month?", "payroll_record_employees", "Payroll Person"),
        ("which employee is WFH today?", "attendance_wfh", "WFH Person"),
        ("which employee got paid salary these month?", "payroll_paid_employees", "Paid Person"),
        ("which employee take leave on these month?", "leave_taken", "Leave Person"),
        ("which employee resignation these month?", "resignation_month", "Resigned Person"),
        ("which employee report after 10 AM everyday?", "attendance_after_time", "Late Person"),
    ],
)
def test_exact_observed_questions_route_to_live_data(monkeypatch, current_month, question, intent, needle):
    monkeypatch.setattr(live, "_query", fake_query)
    result = live.route_live_data(question, 41, ALLOW_ALL)
    assert result["intent"] == intent
    assert result["authorized"] is True
    assert needle in result["response"]


@pytest.mark.parametrize(
    "question,intent",
    [
        ("who got paid this month?", "payroll_paid_employees"),
        ("who received salary this month?", "payroll_paid_employees"),
        ("list paid employees this month", "payroll_paid_employees"),
        ("whose payroll was generated this month?", "payroll_record_employees"),
        ("who took leave this month?", "leave_taken"),
        ("who is on leave today?", "leave_taken"),
        ("employees on leave this month", "leave_taken"),
        ("who came after 10 am today?", "attendance_after_time"),
        ("who checked in after 10:00 AM?", "attendance_after_time"),
        ("who reports after 10 am every day?", "attendance_after_time"),
        ("who resigned this month?", "resignation_month"),
        ("list employees who resigned this month", "resignation_month"),
    ],
)
def test_live_data_paraphrases(monkeypatch, current_month, question, intent):
    monkeypatch.setattr(live, "_query", fake_query)
    assert live.route_live_data(question, 41, ALLOW_ALL)["intent"] == intent


@pytest.mark.parametrize("question", [
    "how do I generate payroll?", "how do I approve leave?",
    "where do I view attendance?", "how do I edit an employee?",
])
def test_workflow_controls_do_not_match_live_data(question):
    assert live.route_live_data(question, 41, ALLOW_ALL) is None
    assert live.route_workflow_guidance(question)["intent"] == "WORKFLOW_GUIDANCE"


def test_paid_query_uses_settlement_history_and_tenant(monkeypatch, current_month):
    calls = []
    monkeypatch.setattr(live, "_query", lambda sql, params, one=False: calls.append((sql, params)) or [])
    live.payroll("who got paid this month", 73, "paid")
    sql, params = calls[0]
    assert "FROM payments" in sql and "LOWER(py.status)='paid'" in sql
    assert "py.tenant_id=%s" in sql and params == (73, "2026-09")


def test_leave_uses_approved_overlap_and_unique_employees(monkeypatch, current_month):
    calls = []
    rows = [{"employee_id": 1, "employee_name": "Same Person", "department": "A"},
            {"employee_id": 1, "employee_name": "Same Person", "department": "A"}]
    monkeypatch.setattr(live, "_query", lambda sql, params, one=False: calls.append((sql, params)) or rows)
    response = live.leave("approved", "who took leave this month", 74)
    sql, params = calls[0]
    assert "LOWER(TRIM(l.status))='approved'" in sql
    assert "l.start_date<=%s AND l.end_date>=%s" in sql
    assert params == (74, date(2026, 9, 30), date(2026, 9, 1))
    assert response.count("Same Person") == 1


def test_every_day_means_every_recorded_first_checkin(monkeypatch, current_month):
    calls = []
    monkeypatch.setattr(live, "_query", lambda sql, params, one=False: calls.append((sql, params)) or [])
    response = live.attendance_after("who reports after 10:30 am every day", 75)
    sql, params = calls[0]
    assert "MIN(ec.checkin_time) first_checkin" in sql
    assert "HAVING SUM(TIME(d.first_checkin)>%s)=COUNT(*)" in sql
    assert params == (75, date(2026, 9, 1), date(2026, 9, 30), 75, "10:30:00")
    assert "every day with a recorded check-in" in response


def test_resignation_employee_question_deduplicates_events(monkeypatch, current_month):
    monkeypatch.setattr(live, "_query", lambda *args, **kwargs: [
        {"employee_id": 9, "employee_name": "Repeat Person", "department": "A"},
        {"employee_id": 9, "employee_name": "Repeat Person", "department": "A"},
    ])
    response = live.resignations("month", "who resigned this month", 76)
    assert response.count("Repeat Person") == 1


def test_permission_denial_is_terminal_for_new_intent(monkeypatch):
    monkeypatch.setattr(live, "_query", lambda *args, **kwargs: pytest.fail("query entered"))
    result = live.route_live_data("who got paid this month", 77, lambda permission: False)
    assert result["intent"] == "payroll_paid_employees"
    assert result["authorized"] is False
