"""Phase 1 dashboard-metric integrity tests (no DB required).

Proves GET /api/attendance/summary computes every dashboard figure from the
seeded database rows (no mock, demo, or hardcoded values) and that failures
degrade without leaking internal error details.
"""
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask, g

from routes.attendance import attendance_bp


class ScriptedCursor:
    def __init__(self, fetch_sequence):
        self.fetch_sequence = list(fetch_sequence)
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def _next(self):
        if not self.fetch_sequence:
            return {}
        step = self.fetch_sequence.pop(0)
        return step if isinstance(step, dict) else {}

    def fetchone(self):
        return self._next().get("fetchone")

    def fetchall(self):
        return self._next().get("fetchall", [])

    def close(self):
        pass


class FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self, dictionary=False):
        return self._cursor

    def close(self):
        pass


def _make_app(perms=frozenset({"*"})):
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 1
        g.user_id = 3
        g.user_role = "COMPANY_ADMIN"
        g.employee_id = 103
        g.permissions = perms

    app.register_blueprint(attendance_bp, url_prefix="/api/attendance")
    return app.test_client()


def _summary_env(status_rows, total=10, leave_count=0, holiday=None):
    """Script the three summary queries: total, per-status counts, approved leave."""
    cursor = ScriptedCursor([
        {"fetchone": {"total": total}},
        {"fetchall": status_rows},
        {"fetchone": {"leave_count": leave_count}},
    ])
    conn = FakeConn(cursor)
    db_patch = patch("routes.attendance.get_db_connection", return_value=conn)
    day_patch = patch("routes.attendance.today_local", return_value=date(2026, 9, 9))
    holiday_patch = patch("routes.attendance.get_company_holiday", return_value=holiday)
    return cursor, db_patch, day_patch, holiday_patch


def test_summary_metrics_are_derived_from_rows():
    client = _make_app()
    cursor, db_patch, day_patch, holiday_patch = _summary_env(
        status_rows=[{"status": "Present", "count": 4}, {"status": "WFH", "count": 2}],
        total=10,
        leave_count=3,
    )
    with db_patch, day_patch, holiday_patch:
        resp = client.get("/api/attendance/summary")
    body = resp.json
    assert resp.status_code == 200 and body["success"] is True
    data = body["data"]
    # Every figure traces back to the seeded rows: present 4, wfh 2,
    # on-leave max(table, leave_requests) = 3, absent = 10-4-3-2 = 1.
    assert data["total_employees"] == 10
    assert data["present_today"] == 4
    assert data["wfh"] == 2
    assert data["on_leave"] == 3
    assert data["absent_today"] == 1
    assert data["is_company_holiday"] is False
    # Queries are tenant-scoped.
    assert all("tenant_id=%s" in sql for sql, _ in cursor.executed)


def test_summary_counts_late_as_present():
    client = _make_app()
    cursor, db_patch, day_patch, holiday_patch = _summary_env(
        status_rows=[{"status": "Present", "count": 2}, {"status": "Late", "count": 1}],
        total=5,
        leave_count=0,
    )
    with db_patch, day_patch, holiday_patch:
        resp = client.get("/api/attendance/summary")
    data = resp.json["data"]
    assert data["present_today"] == 3
    assert data["absent_today"] == 2


def test_summary_holiday_yields_zero_absent():
    client = _make_app()
    cursor, db_patch, day_patch, holiday_patch = _summary_env(
        status_rows=[], total=10, leave_count=0,
        holiday={"name": "Diwali", "date": "2026-09-09"},
    )
    with db_patch, day_patch, holiday_patch:
        resp = client.get("/api/attendance/summary")
    data = resp.json["data"]
    assert data["is_company_holiday"] is True
    assert data["absent_today"] == 0


def test_summary_failure_is_generic_and_does_not_leak_details():
    client = _make_app()
    with patch("routes.attendance.get_db_connection", side_effect=RuntimeError("password detail leaked here")):
        resp = client.get("/api/attendance/summary")
    body = resp.json
    assert resp.status_code == 200
    assert body["success"] is False
    assert "password detail" not in body["message"]
    assert body["message"] == "Attendance summary is temporarily unavailable."
    assert body["data"]["total_employees"] == 0


def test_summary_requires_reports_permission():
    client = _make_app(perms=frozenset({"employee.self.read"}))
    with patch("routes.attendance.get_db_connection", return_value=MagicMock()):
        resp = client.get("/api/attendance/summary")
    assert resp.status_code == 403
    assert resp.json["code"] == "FORBIDDEN"
