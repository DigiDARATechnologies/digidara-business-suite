"""Canonical payroll lifecycle, settlement linkage and exact half-day leave."""


def _column(cursor, table, column, definition):
    cursor.execute('SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s LIMIT 1', (table,column))
    if not cursor.fetchone():
        cursor.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')


def _index(cursor, table, name, definition):
    cursor.execute('SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s LIMIT 1', (table,name))
    if not cursor.fetchone():
        cursor.execute(f'CREATE UNIQUE INDEX {name} ON {table}{definition}')


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""SELECT id FROM leave_requests WHERE total_days<=0 OR total_days<>FLOOR(total_days)
                          LIMIT 1""")
        if cursor.fetchone():
            raise RuntimeError('Ambiguous fractional leave data; operator review required')
        cursor.execute('ALTER TABLE leave_requests MODIFY total_days DECIMAL(5,2) NOT NULL DEFAULT 1.00')
        _column(cursor,'payroll','finalized_at','DATETIME NULL')
        _column(cursor,'payroll','finalized_by','INT NULL')
        _column(cursor,'payments','payroll_id','INT NULL')
        _column(cursor,'payments','settled_at','DATETIME NULL')
        _column(cursor,'payments','settled_by','INT NULL')
        _column(cursor,'payments','legacy_unlinked','BOOLEAN NOT NULL DEFAULT TRUE')
        _index(cursor,'payroll','uq_payroll_tenant_period','(tenant_id,employee_id,month)')
        _index(cursor,'payroll','uq_payroll_scope','(tenant_id,id)')
        _index(cursor,'payments','uq_payment_payroll','(payroll_id)')
        cursor.execute("SELECT 1 FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='payments' AND CONSTRAINT_NAME='fk_payment_payroll' LIMIT 1")
        if not cursor.fetchone():
            cursor.execute('ALTER TABLE payments ADD CONSTRAINT fk_payment_payroll FOREIGN KEY (tenant_id,payroll_id) REFERENCES payroll(tenant_id,id)')
        cursor.execute("""CREATE TABLE IF NOT EXISTS payroll_adjustments (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id BIGINT NOT NULL,
            payroll_id INT NOT NULL,
            adjustment_type ENUM('CREDIT','DEBIT') NOT NULL,
            amount DECIMAL(12,2) NOT NULL,
            reason VARCHAR(500) NOT NULL,
            created_by INT NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_adjustment_scope (tenant_id,payroll_id,id),
            FOREIGN KEY (tenant_id,payroll_id) REFERENCES payroll(tenant_id,id),
            CHECK (amount>0)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
    finally:
        cursor.close()
