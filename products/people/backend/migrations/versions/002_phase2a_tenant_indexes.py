"""Tenant-first indexes for Phase 2A query patterns. Additive and safe to retain on rollback."""

INDEXES = {
    "employees": [("idx_employees_tenant_status", "tenant_id,status"), ("idx_employees_tenant_email", "tenant_id,email")],
    "attendance": [("idx_attendance_tenant_employee_date", "tenant_id,employee_id,date"), ("idx_attendance_tenant_date_status", "tenant_id,date,status")],
    "leave_requests": [("idx_leave_tenant_employee_status", "tenant_id,employee_id,status"), ("idx_leave_tenant_status_dates", "tenant_id,status,start_date,end_date")],
    "payments": [("idx_payments_tenant_employee_month", "tenant_id,employee_id,month"), ("idx_payments_tenant_month_status", "tenant_id,month,status")],
    "payroll": [("idx_payroll_tenant_employee_month", "tenant_id,employee_id,month"), ("idx_payroll_tenant_month_status", "tenant_id,month,status")],
    "employee_documents": [("idx_documents_tenant_employee", "tenant_id,employee_id")],
    "employee_checkins": [("idx_checkins_tenant_employee_time", "tenant_id,employee_id,checkin_time")],
    "resignation_requests": [("idx_resignation_tenant_status", "tenant_id,status,notice_period_end_date")],
    "activity": [("idx_activity_tenant_employee_status", "tenant_id,employee_id,status")],
}


def upgrade(conn):
    cursor = conn.cursor()
    try:
        for table, definitions in INDEXES.items():
            for name, columns in definitions:
                cursor.execute("SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s", (table, name))
                if not cursor.fetchone():
                    cursor.execute(f"CREATE INDEX `{name}` ON `{table}` ({columns})")
        conn.commit()
    finally:
        cursor.close()
