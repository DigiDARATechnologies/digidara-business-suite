"""Enforce tenant ownership for every tenant-scoped table.

The migration preflights every table before executing DDL.  It refuses to add
constraints when NULL or orphan tenant ids exist, so an operator can repair the
data explicitly instead of silently assigning it to the wrong workspace.

``audit_events`` may be written before a login resolves a tenant and
``scheduled_job_runs`` supports platform-wide jobs (tenant_scope=0), so those
two columns intentionally remain nullable.  Their non-NULL values are still
protected by the same tenant foreign key.
"""


REQUIRED_TENANT_TABLES = (
    "activity",
    "announcements",
    "attendance",
    "company_profile",
    "employee_checkins",
    "employee_credentials",
    "employee_documents",
    "employees",
    "events",
    "integration_deliveries",
    "integration_delivery_attempts",
    "integration_webhook_events",
    "leave_requests",
    "notifications",
    "oauth_login_codes",
    "payments",
    "payroll",
    "payroll_adjustments",
    "resignation_requests",
    "tenant_integration_destinations",
    "tenant_integration_mappings",
    "user_identities",
)

OPTIONAL_TENANT_TABLES = ("audit_events", "scheduled_job_runs")


def _table_exists(cursor, table):
    cursor.execute(
        "SELECT 1 FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s",
        (table,),
    )
    return bool(cursor.fetchone())


def _tenant_column(cursor, table):
    cursor.execute(
        "SELECT IS_NULLABLE,COLUMN_TYPE FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME='tenant_id'",
        (table,),
    )
    return cursor.fetchone()


def _has_direct_tenant_fk(cursor, table):
    cursor.execute(
        "SELECT 1 FROM information_schema.KEY_COLUMN_USAGE "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME='tenant_id' "
        "AND REFERENCED_TABLE_NAME='tenants' AND REFERENCED_COLUMN_NAME='id'",
        (table,),
    )
    return bool(cursor.fetchone())


def _invalid_tenant_count(cursor, table, allow_null):
    predicate = "child.tenant_id IS NOT NULL AND parent.id IS NULL" if allow_null else (
        "child.tenant_id IS NULL OR parent.id IS NULL"
    )
    cursor.execute(
        f"SELECT COUNT(*) FROM `{table}` child "
        f"LEFT JOIN tenants parent ON parent.id=child.tenant_id WHERE {predicate}"
    )
    row = cursor.fetchone()
    return int(row[0] if row else 0)


def upgrade(conn):
    cursor = conn.cursor()
    try:
        missing_constraints = []
        nullable_required = []

        # Complete the full validation pass before the first ALTER TABLE.
        for table in REQUIRED_TENANT_TABLES + OPTIONAL_TENANT_TABLES:
            if not _table_exists(cursor, table):
                raise RuntimeError(f"Tenant integrity migration requires table `{table}`.")
            column = _tenant_column(cursor, table)
            if not column:
                raise RuntimeError(f"Tenant integrity migration requires `{table}.tenant_id`.")

            allow_null = table in OPTIONAL_TENANT_TABLES
            invalid = _invalid_tenant_count(cursor, table, allow_null)
            if invalid:
                kind = "orphan" if allow_null else "NULL or orphan"
                raise RuntimeError(f"Cannot constrain `{table}`: found {invalid} {kind} tenant row(s).")

            if not allow_null and str(column[0]).upper() == "YES":
                nullable_required.append((table, column[1]))
            if not _has_direct_tenant_fk(cursor, table):
                missing_constraints.append(table)

        for table, column_type in nullable_required:
            cursor.execute(f"ALTER TABLE `{table}` MODIFY tenant_id {column_type} NOT NULL")

        for table in missing_constraints:
            constraint = f"fk_{table}_tenant"
            cursor.execute(
                f"ALTER TABLE `{table}` ADD CONSTRAINT `{constraint}` "
                "FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT"
            )
    finally:
        cursor.close()
