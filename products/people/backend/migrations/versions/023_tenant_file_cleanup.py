"""Durable cleanup queue for tenant-owned uploaded files.

The queue deliberately has no tenant_id: its entries must survive deletion of
the tenant row long enough for the filesystem cleanup worker to process them.
"""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tenant_file_cleanup (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                storage_type VARCHAR(32) NOT NULL,
                file_path VARCHAR(500) NOT NULL,
                attempts INT NOT NULL DEFAULT 0,
                last_error VARCHAR(500) NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uq_tenant_file_cleanup (storage_type, file_path)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
    finally:
        cursor.close()
