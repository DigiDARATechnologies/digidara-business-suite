"""Settlement dates an administrator can record for a salary payment.

Bug: the employee payment page gave no way to enter or correct the date the
payment was recorded against. The date is now supplied by the administrator and
validated, and a paid record can be re-dated without changing any amount.
"""
import datetime

import pytest
from flask import Flask, g

from routes import admin_payroll
from services import payroll_integrity as payroll


@pytest.fixture
def client(monkeypatch):
    """A blueprint client whose database is booby-trapped.

    Every rejection in this module must happen before any query is issued, so a
    connection attempt proves the validation was skipped.
    """
    app = Flask(__name__)
    app.register_blueprint(admin_payroll.admin_payroll_bp, url_prefix="/api/admin/payroll")

    @app.before_request
    def _identity():
        g.tenant_id = 1
        g.user_id = 7
        g.employee_id = 101
        g.user_role = "COMPANY_ADMIN"
        g.permissions = frozenset({"*"})

    def explode():
        raise AssertionError("an invalid payment date must be rejected before the database is touched")

    monkeypatch.setattr(admin_payroll, "get_db_connection", explode)
    return app.test_client()


class FakeCursor:
    def __init__(self, row, rowcounts):
        self._row = row
        self._rowcounts = list(rowcounts)
        self.executed = []
        self.rowcount = 0

    def execute(self, sql, params=None):
        self.executed.append((" ".join(str(sql).split()), params))
        self.rowcount = self._rowcounts.pop(0) if self._rowcounts else 0

    def fetchone(self):
        return self._row

    def close(self):
        pass


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self, dictionary=False):
        return self._cursor


TODAY = datetime.date.today()
YESTERDAY = TODAY - datetime.timedelta(days=1)


def test_today_is_accepted_and_the_time_of_day_is_kept():
    now = datetime.datetime(2026, 5, 4, 11, 30, 15)
    assert payroll.settlement_moment(now, None) is now
    assert payroll.settlement_moment(now, now.date().isoformat()) == now


def test_a_chosen_day_keeps_the_settlement_time():
    now = datetime.datetime(2026, 5, 4, 11, 30, 15)
    moment = payroll.settlement_moment(now, YESTERDAY.isoformat())
    assert moment.date() == YESTERDAY and moment.time() == now.time()


@pytest.mark.parametrize("value", ["2026-1-1", "01-01-2026", "2026-13-01", "2026-02-30", "", None, 20260101, True])
def test_malformed_dates_are_rejected(value):
    with pytest.raises(payroll.PayrollError):
        payroll.payment_day(value)


def test_a_future_settlement_date_is_rejected():
    with pytest.raises(payroll.PayrollError):
        payroll.payment_day((TODAY + datetime.timedelta(days=1)).isoformat())
    assert payroll.payment_day(TODAY.isoformat()) == TODAY


def test_reschedule_moves_the_payroll_and_the_payment_row_together():
    cursor = FakeCursor({"id": 5, "status": "Paid", "payment_date": TODAY}, [0, 1, 1])
    recorded = payroll.reschedule(FakeConnection(cursor), 1, 5, 7, YESTERDAY)
    assert recorded == YESTERDAY.isoformat()
    statements = [statement for statement, _ in cursor.executed]
    assert statements[0].startswith("SELECT * FROM payroll")
    assert statements[1].startswith("UPDATE payroll SET payment_date=%s")
    assert cursor.executed[1][1] == (YESTERDAY, 5, 1, "Paid")
    assert statements[2].startswith("UPDATE payments SET settled_at=%s")
    assert cursor.executed[2][1] == (datetime.datetime.combine(YESTERDAY, datetime.time()), 1, 5)


def test_an_unpaid_record_cannot_be_re_dated():
    cursor = FakeCursor({"id": 5, "status": "Finalized", "payment_date": None}, [0])
    with pytest.raises(payroll.PayrollError) as error:
        payroll.reschedule(FakeConnection(cursor), 1, 5, 7, YESTERDAY)
    assert error.value.code == "PAYROLL_NOT_PAID" and error.value.status == 409
    assert len(cursor.executed) == 1


@pytest.mark.parametrize("payload", [{"payment_date": (TODAY + datetime.timedelta(days=2)).isoformat()}, {"payment_date": "31-01-2026"}, {}])
def test_correcting_a_payment_date_rejects_bad_input_before_the_database(client, payload):
    response = client.patch("/api/admin/payroll/5/payment-date", json=payload)
    assert response.status_code == 400
    assert response.json["code"] == "INVALID_PAYMENT_DATE"


def test_recording_a_payment_rejects_a_future_date_before_the_database(client):
    response = client.put("/api/admin/payroll/process/5", json={"payment_date": "2999-01-01"})
    assert response.status_code == 400
    assert response.json["code"] == "INVALID_PAYMENT_DATE"
