from importlib import import_module


def test_phase1_migration_declares_legacy_tenant_and_all_core_tables():
    migration = import_module("migrations.versions.001_phase1_saas_foundation")
    assert migration.LEGACY_TENANT_SLUG == "digidara"
    source = open(migration.__file__, encoding="utf-8").read()
    for table in ("tenants", "tenant_memberships", "audit_events", "employees", "employee_documents", "company_profile"):
        assert table in source
