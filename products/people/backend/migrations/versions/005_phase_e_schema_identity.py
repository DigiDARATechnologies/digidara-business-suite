"""Reconcile current schema/identity without guessing conflicting account ownership.

MySQL DDL auto-commits. Preflight conflicts first; restart through the runner after
operator resolution. Existing business rows are never deleted. Keep on rollback.
"""
import importlib


def upgrade(conn):
    cursor = conn.cursor()
    try:
        checks = [
            'SELECT employee_id FROM users WHERE employee_id IS NOT NULL GROUP BY employee_id HAVING COUNT(*) > 1',
            'SELECT employee_id FROM employee_credentials GROUP BY employee_id HAVING COUNT(*) > 1',
            'SELECT u.id FROM users u LEFT JOIN employees e ON e.id=u.employee_id WHERE u.employee_id IS NOT NULL AND e.id IS NULL',
            'SELECT tm.id FROM tenant_memberships tm JOIN users u ON u.id=tm.user_id JOIN employees e ON e.id=tm.employee_id WHERE NOT (tm.employee_id <=> u.employee_id) OR tm.tenant_id<>e.tenant_id',
            'SELECT u.id FROM users u JOIN employees e ON e.email=u.email WHERE u.employee_id IS NOT NULL AND e.id<>u.employee_id',
            'SELECT ec.id FROM employee_credentials ec JOIN users u ON u.username=ec.username WHERE NOT (u.employee_id <=> ec.employee_id)',
        ]
        for query in checks:
            cursor.execute(query)
            if cursor.fetchall():
                raise RuntimeError('Identity reconciliation conflict; operator review required')
        # 000 supplies historical prerequisites for fresh databases; 005 is the
        # current reconciliation point for existing installations.
        importlib.import_module('migrations.versions.000_legacy_schema_baseline').upgrade(conn)
        cursor.execute("SELECT 1 FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='users' AND COLUMN_NAME='employee_id' AND REFERENCED_TABLE_NAME='employees'")
        if not cursor.fetchone():
            cursor.execute('ALTER TABLE users ADD CONSTRAINT fk_users_employee FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE SET NULL')
        for table, name in [('users', 'uq_users_employee'), ('employee_credentials', 'uq_legacy_employee')]:
            cursor.execute('SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s', (table, name))
            if not cursor.fetchone():
                cursor.execute(f'CREATE UNIQUE INDEX {name} ON {table} (employee_id)')
        baseline = importlib.import_module('migrations.versions.000_legacy_schema_baseline')
        baseline.add_column(cursor, 'account_activation_tokens', 'delivery_status', "VARCHAR(20) NOT NULL DEFAULT 'PENDING'")
        cursor.execute("""CREATE TABLE IF NOT EXISTS document_file_cleanup (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            file_path VARCHAR(500) NOT NULL UNIQUE,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        # Authentication identity is authoritative; profile login/contact email
        # is the same field in the current UI. Conflict checks above prevent merges.
        cursor.execute('UPDATE employees e JOIN users u ON u.employee_id=e.id SET e.email=u.email WHERE e.email<>u.email')
        cursor.execute('UPDATE employee_credentials ec JOIN users u ON u.employee_id=ec.employee_id SET ec.username=u.username, ec.password=u.password_hash, ec.role=u.role, ec.account_status=u.account_status')
        conn.commit()
    finally:
        cursor.close()
