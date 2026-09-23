"""Deleted employees must leave the operational listings.

Deleting an employee is a soft delete: `routes/employees.py::delete_employee`
sets `employees.status='Terminated'` and suspends the account, so the row is
retained for history. The employee payments page and the employee credentials
page therefore have to exclude terminated employees themselves, or a deleted
employee keeps appearing there after deletion.
"""
import pytest
from datetime import date

from flask import Flask, g

from routes import admin_payroll, auth, payments

TERMINATED_FILTER = "e.status != 'Terminated'"
ALLOW_ALL = lambda permission: True  # noqa: E731


class FakeCursor:
    """Records the SQL it is given and replays canned rows."""

    def __init__(self, rows=None):
        self._rows = list(rows or [])
        self.executed = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.executed.append((" ".join(str(sql).split()), params))

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def close(self):
        pass


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self, dictionary=False):
        return self._cursor

    def close(self):
        pass


def _client(monkeypatch, module, blueprint, prefix, rows=None):
    app = Flask(__name__)
    app.register_blueprint(blueprint, url_prefix=prefix)

    @app.before_request
    def _identity():
        g.tenant_id = 1
        g.user_id = 7
        g.employee_id = 101
        g.user_role = "COMPANY_ADMIN"
        g.permissions = frozenset({"*"})

    cursor = FakeCursor(rows)
    monkeypatch.setattr(module, "get_db_connection", lambda: FakeConnection(cursor))
    return app.test_client(), cursor


def test_the_payments_page_listing_excludes_terminated_employees(monkeypatch):
    client, cursor = _client(monkeypatch, admin_payroll, admin_payroll.admin_payroll_bp,
                             "/api/admin/payroll")
    response = client.get("/api/admin/payroll?month=2026-09")
    assert response.status_code == 200
    sql, params = cursor.executed[0]
    assert TERMINATED_FILTER in sql
    assert params == ("2026-09", 1)


def test_payroll_history_excludes_terminated_employees(monkeypatch):
    client, cursor = _client(monkeypatch, admin_payroll, admin_payroll.admin_payroll_bp,
                             "/api/admin/payroll")
    assert client.get("/api/admin/payroll/history").status_code == 200
    sql, _ = cursor.executed[0]
    assert TERMINATED_FILTER in sql


def test_payroll_summary_counts_match_the_filtered_listing(monkeypatch):
    """The summary cards sit above the listing, so both need the same rule."""
    client, cursor = _client(monkeypatch, admin_payroll, admin_payroll.admin_payroll_bp,
                             "/api/admin/payroll",
                             [{"total_records": 2, "paid_count": 1, "pending_count": 1,
                               "total_payroll": None, "total_deductions": None}])
    assert client.get("/api/admin/payroll/summary?month=2026-09").status_code == 200
    sql, _ = cursor.executed[0]
    assert "JOIN employees" in sql
    assert TERMINATED_FILTER in sql


def test_credentials_listing_excludes_terminated_employees(monkeypatch):
    client, cursor = _client(monkeypatch, auth, auth.auth_bp, "/api")
    response = client.get("/api/credentials")
    assert response.status_code == 200
    sql, params = cursor.executed[0]
    assert TERMINATED_FILTER in sql
    # Accounts with no employee row (pure administrators) must stay listed.
    assert "e.id IS NULL" in sql
    assert params[0] == 1


def test_the_legacy_payments_listing_excludes_terminated_employees(monkeypatch):
    client, cursor = _client(monkeypatch, payments, payments.payments_bp, "/api/payments")
    response = client.get("/api/payments/")
    assert response.status_code == 200
    sql, params = cursor.executed[0]
    assert TERMINATED_FILTER in sql
    assert params == (1,)


# ─── The chatbot's person-level payroll listings ────────────────────────────

def test_chatbot_payroll_people_listings_exclude_terminated_employees(monkeypatch):
    """Same rule for the chatbot's payroll listings. Money aggregates keep the
    ledger intact, so only the person-level queries carry the filter."""
    import services.chatbot_live_data as live

    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 23))
    statements = []

    def fake_query(sql, params, one=False):
        statements.append(" ".join(str(sql).split()))
        return []

    monkeypatch.setattr(live, "_query", fake_query)
    for message in ("employee wise payroll", "show pending payroll",
                    "who got paid this month", "who is the highest paid employee"):
        live.route_live_data(message, 41, ALLOW_ALL)
    assert len(statements) == 4
    assert all(TERMINATED_FILTER in statement for statement in statements)
