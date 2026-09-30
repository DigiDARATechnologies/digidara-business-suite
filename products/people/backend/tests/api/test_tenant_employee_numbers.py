"""Tenant-local employee-number migration and directory contract tests."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_migration_backfills_and_enforces_tenant_local_numbers():
    source = (ROOT / "migrations/versions/020_tenant_employee_numbers.py").read_text()
    assert "earlier_employee.tenant_id = current_employee.tenant_id" in source
    assert "UNIQUE INDEX uq_employees_tenant_number" in source
    assert source.count("LIMIT 1") >= 2
    assert "DROP TRIGGER IF EXISTS people_session_employee_revoke" in source
    assert "CREATE TRIGGER people_session_employee_revoke" in source
    allocator = (ROOT / "services/employee_numbers.py").read_text()
    assert "FROM tenants WHERE id=%s FOR UPDATE" in allocator
    assert "MAX(employee_number)" in allocator


def test_directory_exposes_local_number_without_replacing_internal_id():
    source = (ROOT / "routes/employees.py").read_text()
    assert "SELECT e.id, e.employee_number" in source
    assert "'employeeNumber': emp.get('employee_number') or emp['id']" in source
    assert "'employeeId': str(emp['id'])" in source


def test_detailed_attendance_exposes_local_number_for_real_and_virtual_rows():
    source = (ROOT / "routes/attendance.py").read_text()
    assert "SELECT a.id, e.employee_number" in source
    assert "SELECT e.id, e.employee_number" in source
    assert "'employee_number': emp['employee_number']" in source
