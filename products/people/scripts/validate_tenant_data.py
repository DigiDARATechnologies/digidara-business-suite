"""Read-only tenant integrity report. This script never updates or deletes data."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))
from db import get_db_connection

TABLES = ("employees","attendance","employee_checkins","leave_requests","payments","payroll","activity","employee_documents","resignation_requests","notifications","announcements","events","company_profile")
CHILDREN = ("attendance","employee_checkins","leave_requests","payments","payroll","activity","employee_documents","resignation_requests")


def main():
    conn = get_db_connection(); cursor = conn.cursor()
    failures = 0
    try:
        for table in TABLES:
            cursor.execute(f"SELECT COUNT(*) FROM `{table}` WHERE tenant_id IS NULL")
            count = cursor.fetchone()[0]; failures += count
            print(f"null_tenant.{table}={count}")
        cursor.execute("SELECT COUNT(*) FROM tenant_memberships tm LEFT JOIN tenants t ON t.id=tm.tenant_id LEFT JOIN users u ON u.id=tm.user_id WHERE t.id IS NULL OR u.id IS NULL")
        count = cursor.fetchone()[0]; failures += count; print(f"orphan_memberships={count}")
        for table in CHILDREN:
            cursor.execute(f"SELECT COUNT(*) FROM `{table}` c JOIN employees e ON e.id=c.employee_id WHERE c.tenant_id<>e.tenant_id")
            count = cursor.fetchone()[0]; failures += count; print(f"tenant_mismatch.{table}={count}")
        cursor.execute("SELECT COUNT(*) FROM company_profile cp LEFT JOIN tenants t ON t.id=cp.tenant_id WHERE t.id IS NULL")
        count = cursor.fetchone()[0]; failures += count; print(f"invalid_company_profile_owner={count}")
        cursor.execute("SELECT COUNT(*) FROM employee_documents WHERE tenant_id IS NULL OR file_path IS NULL OR file_path='' ")
        count = cursor.fetchone()[0]; failures += count; print(f"invalid_document_metadata={count}")
        cursor.execute("SELECT COUNT(*) FROM payroll WHERE tenant_id IS NULL")
        print(f"payroll_without_tenant={cursor.fetchone()[0]}")
        print(f"result={'PASS' if failures == 0 else 'FAIL'}")
        raise SystemExit(0 if failures == 0 else 2)
    finally:
        cursor.close(); conn.close()


if __name__ == "__main__": main()
