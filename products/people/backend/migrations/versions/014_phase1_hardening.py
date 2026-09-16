"""Phase 1 hardening: leave approval tracking and search-supporting indexes.

Adds authoritative approval/rejection tracking to leave_requests and
composite indexes that back the employee directory's default Active filter
and the approvals queue. Column additions are NULL-safe for existing rows.
"""


def _column(cursor, table, column, definition):
    cursor.execute('SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s LIMIT 1', (table, column))
    if not cursor.fetchone():
        cursor.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')


def _index(cursor, table, name, definition):
    cursor.execute('SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s LIMIT 1', (table, name))
    if not cursor.fetchone():
        cursor.execute(f'CREATE INDEX {name} ON {table}{definition}')


def _constraint(cursor, name):
    cursor.execute("SELECT 1 FROM information_schema.TABLE_CONSTRAINTS WHERE CONSTRAINT_SCHEMA=DATABASE() AND CONSTRAINT_NAME=%s LIMIT 1", (name,))
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        _column(cursor, 'leave_requests', 'approved_by', 'INT NULL')
        _column(cursor, 'leave_requests', 'approved_at', 'DATETIME NULL')
        _column(cursor, 'leave_requests', 'rejected_at', 'DATETIME NULL')
        if not _constraint(cursor, 'fk_leave_approved_by'):
            cursor.execute('ALTER TABLE leave_requests ADD CONSTRAINT fk_leave_approved_by FOREIGN KEY (approved_by) REFERENCES users(id)')
        _index(cursor, 'leave_requests', 'idx_leave_requests_tenant_status', '(tenant_id, status)')
        _index(cursor, 'employees', 'idx_employees_tenant_status', '(tenant_id, status)')
    finally:
        cursor.close()
