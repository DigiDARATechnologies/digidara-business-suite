"""Durable logical occurrences and append-only attempt history; no payloads."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scheduled_job_runs (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                job_key VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
                tenant_id BIGINT NULL,
                tenant_scope BIGINT GENERATED ALWAYS AS (COALESCE(tenant_id,0)) STORED,
                scheduled_for DATETIME NOT NULL,
                started_at DATETIME NULL,
                finished_at DATETIME NULL,
                status ENUM('pending','running','succeeded','failed','retryable','skipped') NOT NULL DEFAULT 'pending',
                attempt INT NOT NULL DEFAULT 0,
                execution_token CHAR(32) NULL,
                error_summary VARCHAR(64) NULL,
                next_attempt_at DATETIME NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uq_job_occurrence (job_key,tenant_scope,scheduled_for),
                KEY ix_job_due (status,next_attempt_at),
                FOREIGN KEY (tenant_id) REFERENCES tenants(id),
                CHECK (tenant_id IS NULL OR tenant_id > 0)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scheduled_job_attempts (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                run_id BIGINT NOT NULL,
                attempt INT NOT NULL,
                execution_token CHAR(32) NOT NULL,
                started_at DATETIME NOT NULL,
                finished_at DATETIME NULL,
                status ENUM('running','succeeded','failed','skipped') NOT NULL,
                error_summary VARCHAR(64) NULL,
                UNIQUE KEY uq_job_attempt (run_id,attempt),
                FOREIGN KEY (run_id) REFERENCES scheduled_job_runs(id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        conn.commit()
    finally:
        cursor.close()
