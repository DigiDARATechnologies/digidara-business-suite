# MySQL Migration Rehearsal

- Database: `digidara_phase2a_rehearsal_20260903` (explicitly isolated local database)
- Server: MySQL 8.0.41 on localhost
- Command: `.\.venv\Scripts\python.exe scripts\rehearse_mysql_migrations.py --database digidara_phase2a_rehearsal_20260903`
- Order: legacy `init_db()` schema → `001_phase1_saas_foundation` → `002_phase2a_tenant_indexes` → complete rerun
- Result: PASS; two migration ledger entries; idempotent rerun PASS.

Validation found exactly one `digidara` tenant, zero orphan memberships, and zero null tenant IDs in employees, attendance, check-ins, leave, payments, payroll, activity, documents, resignations, notifications, announcements, events and company profile. Foreign-key creation completed. Tenant-first composite indexes were created for sensitive query patterns.

The rehearsal database contained the normal bootstrap admin/employee fixture. Production deployment still requires a backup, restore verification, production-like sanitized volume rehearsal, row-count/checksum reconciliation and `scripts/validate_tenant_data.py` before traffic. Rollback is restore to the pre-migration backup; additive columns/indexes may remain during application rollback. Do not drop tenant data after tenant-aware writes begin.
