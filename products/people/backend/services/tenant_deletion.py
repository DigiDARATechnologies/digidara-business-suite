from mysql.connector import IntegrityError


def delete_tenant_data(cursor, tenant_id):
    """Delete every row owned by one tenant, respecting FK dependency order."""
    cursor.execute("""
        DELETE attempt
        FROM scheduled_job_attempts attempt
        JOIN scheduled_job_runs run ON run.id=attempt.run_id
        WHERE run.tenant_id=%s
    """, (tenant_id,))
    deleted = {"scheduled_job_attempts": cursor.rowcount}
    cursor.execute("""
        SELECT TABLE_NAME
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA=DATABASE()
          AND COLUMN_NAME='tenant_id'
          AND TABLE_NAME<>'tenants'
        ORDER BY TABLE_NAME
    """)
    remaining = {row[0] if not isinstance(row, dict) else row["TABLE_NAME"] for row in cursor.fetchall()}
    while remaining:
        progress = False
        for table in sorted(tuple(remaining)):
            try:
                cursor.execute(f"DELETE FROM `{table}` WHERE tenant_id=%s", (tenant_id,))
            except IntegrityError:
                continue
            deleted[table] = cursor.rowcount
            remaining.remove(table)
            progress = True
        if not progress:
            raise RuntimeError(f"Could not safely clear tenant tables: {sorted(remaining)}")
    cursor.execute("DELETE FROM tenants WHERE id=%s", (tenant_id,))
    if cursor.rowcount != 1:
        raise RuntimeError("Organization row was not deleted")
    deleted["tenants"] = 1
    return deleted
