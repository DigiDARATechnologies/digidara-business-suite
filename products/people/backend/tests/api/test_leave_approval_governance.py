"""Phase 1 leave-approval governance tests (no DB required).

Covers the hardening added in migration 014 + routes/approvals.py:
- self-approval / self-rejection prevention (SELF_APPROVAL_FORBIDDEN)
- approval and rejection actor/timestamp tracking in the UPDATE
- demo data endpoint removal
- permission enforcement and tenant-scoped not-found handling
- approver fields surfaced by the queue and workflow-history endpoints
"""
from unittest.mock import MagicMock, patch

from flask import Flask, g

from routes.approvals import approvals_bp


class ScriptedCursor:
    """Cursor whose fetchone/fetchall results are consumed in order; every
    executed statement is recorded so tests can assert the exact SQL."""

    def __init__(self, script):
        self.script = list(script)
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchone(self):
        step = self.script.pop(0) if self.script else {}
        return step.get("fetchone")

    def fetchall(self):
        step = self.script.pop(0) if self.script else {}
        return step.get("fetchall", [])

    def close(self):
        pass


class FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor
        self.commits = 0
        self.rollbacks = 0

    def cursor(self, dictionary=False):
        return self._cursor

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        pass


LEAVE_ROW = {
    "id": 9, "tenant_id": 1, "employee_id": 5, "leave_type": "Casual Leave",
    "start_date": "2026-09-21", "end_date": "2026-09-22", "total_days": 2,
    "status": "Pending", "admin_remark": None,
}


def _make_app(perms=frozenset({"*"}), employee_id=103, user_id=3):
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 1
        g.user_id = user_id
        g.user_role = "COMPANY_ADMIN"
        g.employee_id = employee_id
        g.permissions = perms

    app.register_blueprint(approvals_bp, url_prefix="/api/approvals")
    return app.test_client()


def _approval_env(script):
    cursor = ScriptedCursor(script)
    conn = FakeConn(cursor)
    db_patch = patch("routes.approvals.get_db_connection", return_value=conn)
    audit_patch = patch("services.audit_service.get_db_connection", return_value=MagicMock())
    return cursor, conn, db_patch, audit_patch


# ── Self-approval prevention ─────────────────────────────────────────────────

def test_self_approval_is_forbidden():
    client = _make_app(employee_id=5)  # actor's employee profile == requester
    cursor, conn, db_patch, audit_patch = _approval_env([{"fetchone": {"employee_id": 5}}])
    with db_patch, audit_patch:
        resp = client.put("/api/approvals/leave/9", json={"status": "Approved"})
    body = resp.json
    assert resp.status_code == 403
    assert body["code"] == "SELF_APPROVAL_FORBIDDEN"
    # Only the requester lookup ran; the state-changing UPDATE must not run.
    assert len(cursor.executed) == 1
    assert "SELECT employee_id FROM leave_requests" in cursor.executed[0][0]
    assert conn.commits == 0


def test_self_rejection_is_forbidden():
    client = _make_app(employee_id=5)
    cursor, conn, db_patch, audit_patch = _approval_env([{"fetchone": {"employee_id": 5}}])
    with db_patch, audit_patch:
        resp = client.put("/api/approvals/leave/9", json={"status": "Rejected"})
    assert resp.status_code == 403
    assert resp.json["code"] == "SELF_APPROVAL_FORBIDDEN"
    assert conn.commits == 0


def test_admin_can_approve_other_employees_leave():
    client = _make_app(employee_id=103)
    cursor, conn, db_patch, audit_patch = _approval_env([
        {"fetchone": {"employee_id": 5}},   # requester lookup (different employee)
        {"fetchone": dict(LEAVE_ROW)},      # transition row lock
        {},                                 # UPDATE
    ])
    with db_patch, audit_patch:
        resp = client.put("/api/approvals/leave/9", json={"status": "Approved", "admin_remark": "ok"})
    assert resp.status_code == 200
    assert resp.json["success"] is True
    # executed: requester lookup, row lock, overlap re-check, UPDATE
    update_sql = cursor.executed[3][0]
    assert "approved_at=NOW()" in update_sql
    assert "approved_by=%s" in update_sql
    assert "AND id<>%s" in cursor.executed[2][0]  # overlap re-check ran
    assert conn.commits == 1


def test_platform_admin_without_employee_profile_can_approve():
    client = _make_app(employee_id=None)  # e.g. PLATFORM_SUPER_ADMIN
    cursor, conn, db_patch, audit_patch = _approval_env([
        {"fetchone": {"employee_id": 5}},
        {"fetchone": dict(LEAVE_ROW)},
        {},
    ])
    with db_patch, audit_patch:
        resp = client.put("/api/approvals/leave/9", json={"status": "Approved"})
    assert resp.status_code == 200
    assert "approved_at=NOW()" in cursor.executed[3][0]


def test_rejection_records_rejected_at_and_actor():
    client = _make_app(employee_id=103)
    cursor, conn, db_patch, audit_patch = _approval_env([
        {"fetchone": {"employee_id": 5}},
        {"fetchone": dict(LEAVE_ROW)},
        {},
    ])
    with db_patch, audit_patch:
        resp = client.put("/api/approvals/leave/9", json={"status": "Rejected", "admin_remark": "conflict"})
    assert resp.status_code == 200
    update_sql = cursor.executed[2][0]
    assert "rejected_at=NOW()" in update_sql
    assert "approved_by=%s" in update_sql
    assert "approved_at=NOW()" not in update_sql


def test_actor_user_id_is_bound_on_approval():
    client = _make_app(employee_id=103, user_id=42)
    cursor, conn, db_patch, audit_patch = _approval_env([
        {"fetchone": {"employee_id": 5}},
        {"fetchone": dict(LEAVE_ROW)},
        {},
    ])
    with db_patch, audit_patch:
        client.put("/api/approvals/leave/9", json={"status": "Approved", "admin_remark": "ok"})
    assert cursor.executed[3][1] == ("Approved", "ok", 42, 9, 1)


# ── Contract and permission enforcement ──────────────────────────────────────

def test_invalid_status_is_rejected():
    client = _make_app()
    cursor, conn, db_patch, audit_patch = _approval_env([])
    with db_patch, audit_patch:
        resp = client.put("/api/approvals/leave/9", json={"status": "Maybe"})
    assert resp.status_code == 400
    assert conn.commits == 0


def test_missing_leave_is_tenant_scoped_not_found():
    client = _make_app()
    cursor, conn, db_patch, audit_patch = _approval_env([{"fetchone": None}])
    with db_patch, audit_patch:
        resp = client.put("/api/approvals/leave/999", json={"status": "Approved"})
    assert resp.status_code == 404
    assert resp.json["code"] == "NOT_FOUND"


def test_demo_data_endpoint_is_removed():
    client = _make_app()
    cursor, conn, db_patch, audit_patch = _approval_env([])
    with db_patch, audit_patch:
        resp = client.post("/api/approvals/leave/demo")
    assert resp.status_code == 404


def test_employee_without_approve_permission_is_denied():
    client = _make_app(perms=frozenset({"employee.self.read"}))
    cursor, conn, db_patch, audit_patch = _approval_env([])
    with db_patch, audit_patch:
        resp = client.put("/api/approvals/leave/9", json={"status": "Approved"})
    assert resp.status_code == 403
    assert resp.json["code"] == "FORBIDDEN"


# ── Approver fields surfaced by reads ────────────────────────────────────────

def test_pending_queue_includes_approver_fields():
    client = _make_app()
    row = dict(LEAVE_ROW)
    row.update({"approved_by": 3, "approved_at": "2026-09-10 10:00:00",
                "rejected_at": None, "approved_by_name": "admin1"})
    cursor, conn, db_patch, audit_patch = _approval_env([{"fetchall": [row]}])
    with db_patch, audit_patch:
        resp = client.get("/api/approvals/leave")
    body = resp.json
    assert resp.status_code == 200 and body["success"] is True
    assert body["data"][0]["approved_by_name"] == "admin1"
    assert "approved_by_name" in cursor.executed[0][0]
    assert "LEFT JOIN users u" in cursor.executed[0][0]


def test_workflow_history_includes_approver_fields():
    client = _make_app()
    row = dict(LEAVE_ROW)
    row.update({"approved_by": 3, "approved_at": None,
                "rejected_at": "2026-09-11 09:30:00", "approved_by_name": "admin1"})
    cursor, conn, db_patch, audit_patch = _approval_env([{"fetchall": [row]}])
    with db_patch, audit_patch:
        resp = client.get("/api/approvals/workflow")
    assert resp.status_code == 200
    assert resp.json["data"][0]["rejected_at"] == "2026-09-11 09:30:00"
    assert "rejected_at" in cursor.executed[0][0]
