-- Tenant-aware Google OIDC identity links and single-use login transactions.
-- Safe to re-run. Take a database backup before applying schema migrations.
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS user_identities (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id        INT UNSIGNED NOT NULL,
    user_id          INT UNSIGNED NOT NULL,
    provider         VARCHAR(30) NOT NULL,
    issuer           VARCHAR(255) NOT NULL,
    provider_subject VARCHAR(255) NOT NULL,
    provider_email   VARCHAR(190) NOT NULL,
    email_verified   TINYINT(1) NOT NULL DEFAULT 0,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    last_login_at    DATETIME NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_user_identities_provider_subject_tenant (provider, issuer, provider_subject, tenant_id),
    UNIQUE KEY uq_user_identities_tenant_user_provider (tenant_id, user_id, provider),
    KEY idx_user_identities_tenant_email (tenant_id, provider_email),
    CONSTRAINT fk_user_identities_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_user_identities_user FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_user_identities_email_verified CHECK (email_verified IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS oauth_login_transactions (
    id          VARCHAR(36) NOT NULL,
    tenant_id   INT UNSIGNED NOT NULL,
    provider    VARCHAR(30) NOT NULL,
    state_hash  CHAR(64) NOT NULL,
    nonce       VARCHAR(128) NOT NULL,
    return_path VARCHAR(255) NOT NULL DEFAULT '/dashboard',
    expires_at  DATETIME(6) NOT NULL,
    consumed_at DATETIME(6) NULL,
    created_at  DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    UNIQUE KEY uq_oauth_login_transactions_state (state_hash),
    KEY idx_oauth_login_transactions_tenant (tenant_id),
    KEY idx_oauth_login_transactions_expires (expires_at),
    CONSTRAINT fk_oauth_login_transactions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
