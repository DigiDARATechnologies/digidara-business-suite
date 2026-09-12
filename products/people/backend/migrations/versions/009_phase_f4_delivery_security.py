"""Durable webhook replay and outbound delivery state without payload storage."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='tenant_integration_destinations' AND INDEX_NAME='uq_destination_scope' LIMIT 1")
        if not cursor.fetchone():
            cursor.execute('CREATE UNIQUE INDEX uq_destination_scope ON tenant_integration_destinations(tenant_id,integration_id,id)')
        cursor.execute("""CREATE TABLE IF NOT EXISTS integration_webhook_events (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id BIGINT NOT NULL,
            integration_id BIGINT NOT NULL,
            provider VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            provider_event_id VARCHAR(128) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            event_type VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            signature_verified BOOLEAN NOT NULL,
            processing_status ENUM('RECEIVED','PROCESSED','IGNORED','FAILED') NOT NULL DEFAULT 'RECEIVED',
            failure_code VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL,
            received_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            processed_at DATETIME NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_webhook_event (tenant_id,integration_id,provider,provider_event_id),
            FOREIGN KEY (tenant_id,integration_id) REFERENCES tenant_integrations(tenant_id,id),
            CHECK (signature_verified=1)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS integration_deliveries (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id BIGINT NOT NULL,
            integration_id BIGINT NOT NULL,
            destination_id BIGINT NOT NULL,
            purpose VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            idempotency_key CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            provider_message_id VARCHAR(128) CHARACTER SET ascii COLLATE ascii_bin NULL,
            status ENUM('PENDING','SENDING','SENT','DELIVERED','FAILED','RETRY_SCHEDULED','CANCELLED') NOT NULL DEFAULT 'PENDING',
            attempt_count SMALLINT UNSIGNED NOT NULL DEFAULT 0,
            last_attempt_at DATETIME NULL,
            next_retry_at DATETIME NULL,
            last_error_code VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_delivery_idempotency (tenant_id,integration_id,idempotency_key),
            UNIQUE KEY uq_provider_message (tenant_id,integration_id,provider_message_id),
            UNIQUE KEY uq_delivery_scope (tenant_id,integration_id,id),
            FOREIGN KEY (tenant_id,integration_id) REFERENCES tenant_integrations(tenant_id,id),
            FOREIGN KEY (tenant_id,integration_id,destination_id) REFERENCES tenant_integration_destinations(tenant_id,integration_id,id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS integration_delivery_attempts (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id BIGINT NOT NULL,
            integration_id BIGINT NOT NULL,
            delivery_id BIGINT NOT NULL,
            attempt_number SMALLINT UNSIGNED NOT NULL,
            status ENUM('SENDING','SENT','FAILED') NOT NULL,
            error_code VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL,
            started_at DATETIME NOT NULL,
            completed_at DATETIME NULL,
            UNIQUE KEY uq_delivery_attempt (delivery_id,attempt_number),
            FOREIGN KEY (tenant_id,integration_id,delivery_id) REFERENCES integration_deliveries(tenant_id,integration_id,id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
    finally:
        cursor.close()
