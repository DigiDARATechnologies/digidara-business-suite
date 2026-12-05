"""Work requests: Work From Home, Out of Office and short (1-3 hour) permissions."""


def _table(cursor, name):
    cursor.execute(
        'SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s LIMIT 1',
        (name,)
    )
    return bool(cursor.fetchone())


def _index(cursor, table, name):
    cursor.execute(
        'SELECT 1 FROM information_schema.STATISTICS '
        'WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s LIMIT 1',
        (table, name)
    )
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        if not _table(cursor, 'work_requests'):
            cursor.execute("""
                CREATE TABLE work_requests (
                    id             INT          NOT NULL AUTO_INCREMENT,
                    tenant_id      INT          NOT NULL,
                    employee_id    INT          NOT NULL,
                    request_type   VARCHAR(20)  NOT NULL,
                    start_date     DATE         NOT NULL,
                    end_date       DATE         NOT NULL,
                    start_time     TIME         NULL,
                    end_time       TIME         NULL,
                    duration_hours DECIMAL(3,1) NULL,
                    location       VARCHAR(255) NULL,
                    reason         TEXT         NOT NULL,
                    status         VARCHAR(20)  NOT NULL DEFAULT 'Pending',
                    admin_remark   TEXT         NULL,
                    decided_by     INT          NULL,
                    decided_at     DATETIME     NULL,
                    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
                                                ON UPDATE CURRENT_TIMESTAMP,
                    PRIMARY KEY (id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)
        if not _index(cursor, 'work_requests', 'idx_work_requests_tenant_emp'):
            cursor.execute('CREATE INDEX idx_work_requests_tenant_emp ON work_requests (tenant_id, employee_id, start_date)')
        if not _index(cursor, 'work_requests', 'idx_work_requests_tenant_status'):
            cursor.execute('CREATE INDEX idx_work_requests_tenant_status ON work_requests (tenant_id, status)')
    finally:
        cursor.close()


def downgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute('DROP TABLE IF EXISTS work_requests')
    finally:
        cursor.close()


def describe():
    return "018 – work_requests (WFH, out of office, short permission)"
