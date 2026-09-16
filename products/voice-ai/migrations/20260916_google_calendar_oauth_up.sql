-- Tenant-scoped Google Calendar OAuth and Voice-owned appointments.
CREATE TABLE IF NOT EXISTS api_credentials (
    id INT AUTO_INCREMENT PRIMARY KEY, tenant_id INT NOT NULL,
    provider VARCHAR(50) NOT NULL, credential_ciphertext LONGTEXT NOT NULL,
    key_version VARCHAR(50) NOT NULL, last_four VARCHAR(8) NULL,
    rotated_at DATETIME NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_tenant_provider (tenant_id,provider),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS calendar_oauth_states (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    tenant_id INT NOT NULL,
    state_hash CHAR(64) NOT NULL UNIQUE,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_calendar_oauth_tenant_expiry (tenant_id, expires_at),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS appointments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    tenant_id INT NOT NULL, customer_id INT NULL, lead_reference VARCHAR(100) NULL,
    call_log_id INT NULL, provider VARCHAR(50) NOT NULL, provider_event_id VARCHAR(255) NULL,
    calendar_id VARCHAR(255) NOT NULL, purpose VARCHAR(500) NOT NULL,
    start_time DATETIME NOT NULL, end_time DATETIME NOT NULL, timezone VARCHAR(100) NOT NULL,
    status VARCHAR(40) NOT NULL, idempotency_key VARCHAR(190) NOT NULL,
    proposal_id CHAR(36) NULL, confirmation_expires_at DATETIME NULL,
    failure_category VARCHAR(80) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_appointment_tenant_idempotency (tenant_id, idempotency_key),
    UNIQUE KEY uq_appointment_tenant_event (tenant_id, provider_event_id),
    UNIQUE KEY uq_appointment_tenant_proposal (tenant_id, proposal_id),
    INDEX idx_appointment_tenant_start (tenant_id, start_time),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL,
    FOREIGN KEY (call_log_id) REFERENCES call_logs(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
