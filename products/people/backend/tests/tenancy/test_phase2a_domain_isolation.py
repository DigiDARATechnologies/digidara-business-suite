from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]


def source(name): return (BACKEND / name).read_text(encoding="utf-8")


def test_payroll_routes_require_tenant_predicates():
    for name in ("routes/payroll.py", "routes/payments.py", "routes/admin_payroll.py"):
        text = source(name); assert "g.tenant_id" in text and "tenant_id" in text


def test_approval_mutation_is_tenant_scoped():
    text = source("routes/approvals.py")
    assert "WHERE id=%s AND tenant_id=%s" in text and "leave.approval" in text


def test_notifications_are_tenant_scoped():
    text = source("routes/notifications.py")
    assert text.count("g.tenant_id") >= 10


def test_attendance_aggregations_are_tenant_scoped():
    text = source("routes/attendance.py")
    assert "GROUP BY status" in text and "tenant_id=%s" in text


def test_scheduled_jobs_iterate_active_tenants():
    text = source("app.py")
    assert text.count("SELECT id FROM tenants WHERE status='ACTIVE'") >= 2
    assert "auto_process_all_resignations" in text


def test_hikcentral_queries_use_trusted_tenant():
    text = source("services/sync_service.py")
    assert "tenant_id" in text and "WHERE tenant_id=%s AND employee_id=%s" in text


def test_resignation_approvals_hide_foreign_ids():
    text = source("routes/resignation.py")
    assert text.count("AND tenant_id=%s") >= 5


def test_phase2a_index_migration_has_tenant_first_indexes():
    text = source("migrations/versions/002_phase2a_tenant_indexes.py")
    assert "tenant_id,employee_id,month" in text
    assert "tenant_id,date,status" in text
