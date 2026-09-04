from datetime import date

import services.chatbot_live_data as live


def test_attendance_query_is_tenant_scoped(monkeypatch):
    calls = []
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 3))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)
    monkeypatch.setattr(live, "_query", lambda sql, params, one=False: (calls.append((sql, params)) or []))
    assert "No employees" in live.attendance("absent", "Who is absent today?", 41)
    assert all("tenant_id=%s" in sql and 41 in params for sql, params in calls)


def test_employee_leave_resignation_tenant_scope(monkeypatch):
    calls = []
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 3))
    def fake(sql, params, one=False):
        calls.append((sql, params)); return {"total": 0} if one else []
    monkeypatch.setattr(live, "_query", fake)
    live.employees("active", "Show active employees", 52)
    live.employee_search("Find employee Arun", 52)
    live.department_search("Show employees in Engineering", 52)
    live.leave("pending", "Show pending leave requests", 52)
    live.resignations("pending", "Show pending resignations", 52)
    assert all("tenant_id=%s" in sql and params[0] == 52 for sql, params in calls)


def test_payroll_explicit_month_empty_pending_and_scope(monkeypatch):
    calls = []
    def fake(sql, params, one=False):
        calls.append((sql, params)); return {"record_count": 0} if one else []
    monkeypatch.setattr(live, "_query", fake)
    assert "August 2026" in live.payroll("Show payroll summary for August 2026", 63)
    assert "pending" in live.payroll("Show pending payroll for August 2026", 63).lower()
    assert all("tenant_id=%s" in sql and params == (63, "2026-08") for sql, params in calls)


def test_zero_result_is_terminal_live_response(monkeypatch):
    monkeypatch.setattr(live, "_query", lambda sql, params, one=False: [])
    result = live.route_live_data("Show active employees", 8, lambda permission: True)
    assert result["authorized"] is True
    assert "No active employees" in result["response"]
