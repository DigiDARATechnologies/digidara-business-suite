"""Multi-tenant identity: tenant-scoped user emails and usernames.

Adds users.tenant_id (one identity row per tenant membership) and converts
the global UNIQUE(email)/UNIQUE(username) constraints on users, and the
global UNIQUE(email) on employees, into per-tenant constraints so the same
work email can exist in multiple tenants.

Rollback guidance: once cross-tenant duplicate identities are created under
the per-tenant constraints, the previous global constraints cannot be
restored without data cleanup; restore the pre-migration backup instead.
"""


def _column(cursor, table, column):
    cursor.execute('SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s LIMIT 1', (table, column))
    return bool(cursor.fetchone())


def _index(cursor, table, name):
    cursor.execute('SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s LIMIT 1', (table, name))
    return bool(cursor.fetchone())


def _constraint(cursor, name):
    cursor.execute("SELECT 1 FROM information_schema.TABLE_CONSTRAINTS WHERE CONSTRAINT_SCHEMA=DATABASE() AND CONSTRAINT_NAME=%s LIMIT 1", (name,))
    return bool(cursor.fetchone())


def _fail_if(cursor, sql, message):
    cursor.execute(sql)
    if cursor.fetchone():
        raise RuntimeError(message)


def upgrade(conn):
    cursor = conn.cursor()
    try:
        # Guard 1: every user must belong to exactly one tenant via memberships.
        _fail_if(cursor, 'SELECT user_id FROM tenant_memberships GROUP BY user_id HAVING COUNT(DISTINCT tenant_id) > 1 LIMIT 1',
                 'Users with multiple tenant memberships require operator review')
        _fail_if(cursor, 'SELECT u.id FROM users u LEFT JOIN tenant_memberships tm ON tm.user_id=u.id WHERE tm.id IS NULL LIMIT 1',
                 'Users without a tenant membership require operator review')
        # Guard 2: cross-tenant duplicate emails/usernames must not exist
        # (impossible under the previous global constraints; guard for re-runs).
        _fail_if(cursor, 'SELECT LOWER(u.email) FROM users u GROUP BY LOWER(u.email) HAVING COUNT(*) > 1 LIMIT 1',
                 'Duplicate user emails across tenants require operator review')
        _fail_if(cursor, 'SELECT LOWER(u.username) FROM users u GROUP BY LOWER(u.username) HAVING COUNT(*) > 1 LIMIT 1',
                 'Duplicate usernames across tenants require operator review')

        if not _column(cursor, 'users', 'tenant_id'):
            cursor.execute('ALTER TABLE users ADD COLUMN tenant_id BIGINT NULL')
        cursor.execute('UPDATE users u JOIN tenant_memberships tm ON tm.user_id=u.id SET u.tenant_id=tm.tenant_id WHERE u.tenant_id IS NULL')
        _fail_if(cursor, 'SELECT id FROM users WHERE tenant_id IS NULL LIMIT 1',
                 'Users without a resolvable tenant require operator review')
        cursor.execute('ALTER TABLE users MODIFY tenant_id BIGINT NOT NULL')
        if not _constraint(cursor, 'fk_users_tenant'):
            cursor.execute('ALTER TABLE users ADD CONSTRAINT fk_users_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id)')

        if _index(cursor, 'users', 'email'):
            cursor.execute('ALTER TABLE users DROP INDEX email')
        if not _index(cursor, 'users', 'uq_users_tenant_email'):
            cursor.execute('CREATE UNIQUE INDEX uq_users_tenant_email ON users (tenant_id, email)')
        if _index(cursor, 'users', 'username'):
            cursor.execute('ALTER TABLE users DROP INDEX username')
        if not _index(cursor, 'users', 'uq_users_tenant_username'):
            cursor.execute('CREATE UNIQUE INDEX uq_users_tenant_username ON users (tenant_id, username)')

        if not _column(cursor, 'employee_credentials', 'tenant_id'):
            cursor.execute('ALTER TABLE employee_credentials ADD COLUMN tenant_id BIGINT NULL')
        cursor.execute('UPDATE employee_credentials ec JOIN users u ON u.employee_id=ec.employee_id SET ec.tenant_id=u.tenant_id WHERE ec.tenant_id IS NULL')
        _fail_if(cursor, 'SELECT id FROM employee_credentials WHERE tenant_id IS NULL LIMIT 1',
                 'Employee credentials without a resolvable tenant require operator review')
        cursor.execute('ALTER TABLE employee_credentials MODIFY tenant_id BIGINT NOT NULL')
        if _index(cursor, 'employee_credentials', 'username'):
            cursor.execute('ALTER TABLE employee_credentials DROP INDEX username')
        if not _index(cursor, 'employee_credentials', 'uq_ec_tenant_username'):
            cursor.execute('CREATE UNIQUE INDEX uq_ec_tenant_username ON employee_credentials (tenant_id, username)')

        _fail_if(cursor, 'SELECT tenant_id, email FROM employees GROUP BY tenant_id, email HAVING COUNT(*) > 1 LIMIT 1',
                 'Duplicate employee emails within a tenant require operator review')
        if _index(cursor, 'employees', 'email'):
            cursor.execute('ALTER TABLE employees DROP INDEX email')
        if not _index(cursor, 'employees', 'uq_employees_tenant_email'):
            cursor.execute('CREATE UNIQUE INDEX uq_employees_tenant_email ON employees (tenant_id, email)')
    finally:
        cursor.close()
