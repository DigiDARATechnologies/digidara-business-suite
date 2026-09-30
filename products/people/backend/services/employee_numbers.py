"""Allocate stable employee numbers inside one tenant transaction."""


def next_employee_number(cursor, tenant_id):
    """Return the next tenant-local number while serializing tenant writers."""
    cursor.execute("SELECT id FROM tenants WHERE id=%s FOR UPDATE", (tenant_id,))
    if not cursor.fetchone():
        raise ValueError("Tenant not found")
    cursor.execute(
        "SELECT COALESCE(MAX(employee_number), 0) + 1 AS employee_number "
        "FROM employees WHERE tenant_id=%s",
        (tenant_id,),
    )
    row = cursor.fetchone()
    if isinstance(row, dict):
        return int(row["employee_number"])
    return int(row[0])
