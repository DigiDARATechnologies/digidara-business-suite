"""Regression tests for the AI provider schema fixes (Phase 1 AI scope).

Before these fixes two knowledge providers failed on every call (silently
swallowed by the fan-out), breaking the declared Phase 1 AI capabilities:

- ``EmployeeProfilesProvider`` selected a nonexistent ``employees.name``
  column (the table stores first_name/last_name).
- ``LeaveProvider`` queried a ``leave_types`` table that no migration creates.

These tests pin the corrected behavior: real columns only, tenant-scoped
retrieval that actually returns chunks, and an end-to-end knowledge-route
answer for employee information.
"""
from unittest.mock import MagicMock, patch

from services.ai.unified_ai_service import UnifiedAIService


TENANT = 1


def _mock_db(rows):
    conn = MagicMock()
    cursor = MagicMock()
    cursor.fetchall.return_value = rows
    conn.cursor.return_value = cursor
    return conn, cursor


def _patched(module, rows):
    conn, cursor = _mock_db(rows)
    return patch(module + ".get_db_connection", return_value=conn), cursor


EMPLOYEE_ROWS = [
    {"id": 7, "name": "Alice Engineer", "email": "alice@example.invalid",
     "designation": "AI Engineer", "department": "Technology", "phone": "+91 90000 00001"},
]

LEAVE_POLICY_ROWS = [
    {"id": 3, "title": "Annual Leave Policy",
     "content": "Employees earn 18 days of paid leave per calendar year."},
]


# ── Employee information (EmployeeProfilesProvider) ──────────────────────────

def test_employee_profiles_provider_returns_matches():
    from services.ai.providers.employee_profiles_provider import EmployeeProfilesProvider
    db_patch, cursor = _patched("services.ai.providers.employee_profiles_provider", EMPLOYEE_ROWS)
    with db_patch:
        result = EmployeeProfilesProvider().retrieve("alice engineer", TENANT)
    assert result is not None
    assert result["source"] == "Employee Profiles"
    assert "Alice Engineer" in result["chunks"][0]["text"]
    assert result["chunks"][0]["metadata"]["id"] == 7
    assert result["chunks"][0]["score"] > 0.2


def test_employee_profiles_provider_sql_uses_real_columns():
    from services.ai.providers.employee_profiles_provider import EmployeeProfilesProvider
    db_patch, cursor = _patched("services.ai.providers.employee_profiles_provider", EMPLOYEE_ROWS)
    with db_patch:
        EmployeeProfilesProvider().retrieve("alice", TENANT)
    sql = cursor.execute.call_args[0][0]
    # The display name must be composed from the real columns; a bare
    # `name` column selection is the regression this test guards against.
    assert "CONCAT(first_name, ' ', last_name) AS name" in sql
    assert "SELECT id, name," not in sql
    assert "tenant_id=%s" in sql


def test_employee_profiles_provider_returns_none_without_employees():
    from services.ai.providers.employee_profiles_provider import EmployeeProfilesProvider
    db_patch, _ = _patched("services.ai.providers.employee_profiles_provider", [])
    with db_patch:
        result = EmployeeProfilesProvider().retrieve("alice", TENANT)
    assert result is None


# ── Leave information (LeaveProvider) ────────────────────────────────────────

def test_leave_provider_answers_from_company_policies():
    from services.ai.providers.leave_provider import LeaveProvider
    db_patch, cursor = _patched("services.ai.providers.leave_provider", LEAVE_POLICY_ROWS)
    with db_patch:
        result = LeaveProvider().retrieve("how many leave days", TENANT)
    assert result is not None
    assert result["source"] == "Leave"
    assert "Annual Leave Policy" in result["chunks"][0]["text"]
    # The nonexistent leave_types table must never be queried again.
    executed = [call[0][0] for call in cursor.execute.call_args_list]
    assert all("leave_types" not in sql for sql in executed)


def test_leave_provider_returns_none_without_policies():
    from services.ai.providers.leave_provider import LeaveProvider
    db_patch, cursor = _patched("services.ai.providers.leave_provider", [])
    with db_patch:
        result = LeaveProvider().retrieve("leave entitlement", TENANT)
    assert result is None


# ── End-to-end: knowledge route answers employee information ─────────────────

def test_knowledge_route_surfaces_employee_information():
    """Fan-out across all providers must now surface employee profile chunks
    instead of silently dropping the provider on a schema error."""
    profiles_patch, _ = _patched("services.ai.providers.employee_profiles_provider", EMPLOYEE_ROWS)
    leave_patch, _ = _patched("services.ai.providers.leave_provider", LEAVE_POLICY_ROWS)
    with profiles_patch, leave_patch:
        result = UnifiedAIService().handle_query("alice engineer", TENANT)
    assert result["success"] is True
    assert "Alice Engineer" in result["answer"]
    assert any(s["name"] == "Employee Profiles" for s in result["sources"])
    assert result["confidence"] > 0
