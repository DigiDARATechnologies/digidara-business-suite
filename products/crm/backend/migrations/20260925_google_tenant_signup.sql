-- Apply to an existing CRM MySQL database before deploying Google tenant signup.
-- Take a backup first. Fresh installations receive these tables from schema.sql.
CREATE TABLE IF NOT EXISTS google_signup_transactions (
    id           VARCHAR(36) NOT NULL,
    state_hash   CHAR(64) NOT NULL,
    nonce        VARCHAR(128) NOT NULL,
    company_name VARCHAR(120) NOT NULL,
    expires_at   DATETIME(6) NOT NULL,
    consumed_at  DATETIME(6) NULL,
    created_at   DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    UNIQUE KEY uq_google_signup_transactions_state (state_hash),
    KEY idx_google_signup_transactions_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS google_signup_owners (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    provider_subject VARCHAR(255) NOT NULL,
    tenant_id        INT UNSIGNED NOT NULL,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_google_signup_owners_subject (provider_subject),
    UNIQUE KEY uq_google_signup_owners_tenant (tenant_id),
    CONSTRAINT fk_google_signup_owners_tenant FOREIGN KEY (tenant_id)
        REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
