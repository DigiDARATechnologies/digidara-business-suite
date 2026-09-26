"""Employee Management statistics contract tests (no database required)."""
from datetime import date
from unittest.mock import patch

from flask import Flask, g

from routes.employees import employees_bp


class ScriptedCursor:
    def __init__(self, rows):
        self.rows = list(rows)
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchone(self):
        return self.rows.pop(0)

    def close(self):
        pass


class FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self, dictionary=False):
        return self._cursor

    def close(self):
        pass


def _client():
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 7
        g.user_id = 3
        g.user_role = "COMPANY_ADMIN"
        g.employee_id = 103
        g.permissions = frozenset({"*"})

    app.register_blueprint(employees_bp, url_prefix="/api/employees")
    return app.test_client()


def test_stats_use_employment_status_and_approved_leave_not_checkins():
    cursor = ScriptedCursor([
        {"total": 9, "active": 8, "inactive": 0, "on_leave": 1, "new_this_month": 4},
        {"wfh": 0},
        {"pending": None},
    ])
    conn = FakeConn(cursor)

    with patch("routes.employees.get_db_connection", return_value=conn), \
         patch("routes.employees.today_local", return_value=date(2026, 9, 26)):
        response = _client().get("/api/employees/stats")

    assert response.status_code == 200
    assert response.json["data"] == {
        "total": 9,
        "active": 8,
        "inactive": 0,
        "on_leave": 1,
        "new_this_month": 4,
        "wfh": 0,
        "pending_salary": 0.0,
    }

    stats_sql, stats_params = cursor.executed[0]
    assert "LOWER(TRIM(e.status)) = 'active'" in stats_sql
    assert "LOWER(TRIM(l.status)) = 'approved'" in stats_sql
    assert "NOT EXISTS" in stats_sql
    assert "joining_date >= %s AND e.joining_date < %s" in stats_sql
    assert "attendance" not in stats_sql.lower()
    assert stats_params == (
        date(2026, 9, 26),
        date(2026, 9, 26),
        date(2026, 9, 1),
        date(2026, 10, 1),
        7,
    )


def test_stats_query_is_tenant_scoped():
    cursor = ScriptedCursor([
        {"total": 10, "active": 10, "inactive": 0, "on_leave": 0, "new_this_month": 0},
        {"wfh": 0},
        {"pending": 0},
    ])

    with patch("routes.employees.get_db_connection", return_value=FakeConn(cursor)), \
         patch("routes.employees.today_local", return_value=date(2026, 9, 26)):
        response = _client().get("/api/employees/stats")

    assert response.json["data"]["active"] == 10
    assert all("tenant_id" in sql for sql, _ in cursor.executed)
