"""Phase 1 employee-search sorting tests (no DB required).

Validates the allow-listed sort/order parameters added to GET /api/employees:
- invalid sort fields and directions are rejected with 400
- allow-listed sorts translate to developer-controlled ORDER BY fragments
- the default contract uses the tenant-local employee number
- permission and tenant scoping remain intact
"""
from datetime import date
from unittest.mock import patch

import pytest
from flask import Flask, g

from routes.employees import employees_bp


class RecordingCursor:
    def __init__(self, total=0, rows=None):
        self.total = total
        self.rows = rows or []
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchone(self):
        return {"total": self.total}

    def fetchall(self):
        return self.rows

    def close(self):
        pass


class FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self, dictionary=False):
        return self._cursor

    def close(self):
        pass


ROW = {
    "id": 101, "first_name": "Test", "last_name": "One", "email": "t1@example.invalid",
    "phone": None, "department": "General", "designation": "Engineer", "basic_salary": 1000,
    "status": "Active", "joining_date": "2026-01-01", "hra": 0, "allowances": 0,
    "deductions": 0, "employment_type": "Full-time", "profile_picture": None, "role": "Employee",
}


def _make_app(perms=frozenset({"*"})):
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 1
        g.user_id = 3
        g.user_role = "COMPANY_ADMIN"
        g.employee_id = 103
        g.permissions = perms

    app.register_blueprint(employees_bp, url_prefix="/api/employees")
    return app.test_client()


def _db_env(rows=None, total=0):
    cursor = RecordingCursor(total=total, rows=rows)
    conn = FakeConn(cursor)
    return cursor, patch("routes.employees.get_db_connection", return_value=conn)


def test_invalid_sort_field_is_rejected():
    client = _make_app()
    cursor, db_patch = _db_env()
    with db_patch:
        resp = client.get("/api/employees?sort=salary;DROP")
    assert resp.status_code == 400
    assert "sort" in resp.json["message"].lower()
    assert cursor.executed == []  # rejected before any query runs


def test_invalid_order_is_rejected():
    client = _make_app()
    cursor, db_patch = _db_env()
    with db_patch:
        resp = client.get("/api/employees?sort=name&order=UPWARD")
    assert resp.status_code == 400
    assert cursor.executed == []


def test_default_contract_is_tenant_employee_number_ascending():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch:
        resp = client.get("/api/employees")
    assert resp.status_code == 200
    assert "ORDER BY e.employee_number ASC, e.id ASC" in cursor.executed[1][0]
    assert "ORDER BY CONCAT" not in cursor.executed[1][0]


def test_sort_by_name_descending():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch:
        resp = client.get("/api/employees?sort=name&order=desc")
    assert resp.status_code == 200
    assert "ORDER BY CONCAT(e.first_name, ' ', e.last_name) DESC, e.id ASC" in cursor.executed[1][0]


def test_sort_by_joining_date_ascending():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch:
        resp = client.get("/api/employees?sort=joining_date&order=asc")
    assert resp.status_code == 200
    assert "ORDER BY (e.joining_date IS NULL) ASC, e.joining_date ASC, e.id ASC" in cursor.executed[1][0]


def test_sort_by_status_uses_allowlisted_fragment():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch:
        resp = client.get("/api/employees?sort=status")
    assert resp.status_code == 200
    assert "ORDER BY e.status ASC, e.id ASC" in cursor.executed[1][0]


def test_sort_composes_with_search_filter_and_pagination():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch:
        resp = client.get("/api/employees?search=eng&status=Active&page=2&page_size=25&sort=email&order=desc")
    assert resp.status_code == 200
    count_sql, count_params = cursor.executed[0]
    list_sql, list_params = cursor.executed[1]
    assert "LOWER(TRIM(e.status)) = %s" in count_sql
    assert "ORDER BY e.email DESC, e.id ASC" in list_sql
    assert list_params[-2:] == (25, 25)  # LIMIT/OFFSET after sort params


def test_sort_response_contract_unchanged():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch:
        resp = client.get("/api/employees?sort=name&order=asc")
    body = resp.json
    assert resp.status_code == 200 and body["success"] is True
    assert body["pagination"]["total"] == 1
    assert body["data"][0]["employeeId"] == "101"


def test_directory_includes_configured_basic_salary_for_payroll_processing():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch:
        response = client.get("/api/employees")

    assert response.status_code == 200
    assert response.json["data"][0]["basic_salary"] == 1000
    assert response.json["data"][0]["basicSalary"] == 1000


def test_employee_role_cannot_use_sorting_endpoint():
    client = _make_app(perms=frozenset({"employee.self.read"}))
    cursor, db_patch = _db_env()
    with db_patch:
        resp = client.get("/api/employees?sort=name")
    assert resp.status_code == 403
    assert cursor.executed == []


# ── Approved-leave-today filtering ───────────────────────────────────────────

def test_approved_leave_today_is_a_live_leave_filter():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch, patch("routes.employees.today_local", return_value=date(2026, 9, 26)):
        resp = client.get("/api/employees?status=Approved%20Leave%20Today")
    assert resp.status_code == 200
    count_sql, count_params = cursor.executed[0]
    assert "FROM leave_requests filter_leave" in count_sql
    assert "LOWER(TRIM(filter_leave.status)) = 'approved'" in count_sql
    assert date(2026, 9, 26) in count_params


def test_on_leave_filter_matches_the_effective_displayed_status():
    row = dict(ROW, status="Active", effective_status="On Leave")
    client = _make_app()
    cursor, db_patch = _db_env(rows=[row], total=1)
    with db_patch, patch("routes.employees.today_local", return_value=date(2026, 9, 26)):
        resp = client.get("/api/employees?status=On%20Leave")
    assert resp.status_code == 200
    count_sql, count_params = cursor.executed[0]
    assert "FROM leave_requests filter_leave" in count_sql
    assert "LOWER(TRIM(e.status)) = %s OR EXISTS" in count_sql
    assert count_params == (1, "on leave", date(2026, 9, 26))
    assert resp.json["data"][0]["status"] == "On Leave"


def test_active_filter_excludes_employees_on_approved_leave_today():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[], total=0)
    with db_patch, patch("routes.employees.today_local", return_value=date(2026, 9, 26)):
        resp = client.get("/api/employees?status=Active")
    assert resp.status_code == 200
    count_sql, count_params = cursor.executed[0]
    assert "NOT EXISTS" in count_sql
    assert count_params == (1, "active", date(2026, 9, 26))


def test_default_visibility_keeps_on_leave_employees_visible():
    client = _make_app()
    cursor, db_patch = _db_env(rows=[ROW], total=1)
    with db_patch:
        resp = client.get("/api/employees")
    assert resp.status_code == 200
    assert "e.status IN ('Active', 'On Leave')" in cursor.executed[0][0]


def test_unsupported_status_is_still_rejected():
    client = _make_app()
    cursor, db_patch = _db_env()
    with db_patch:
        resp = client.get("/api/employees?status=Holiday")
    assert resp.status_code == 400
    assert cursor.executed == []
