-- Public Google tenant signup transactions. Safe to re-run.
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS oauth_signup_transactions (
    id                VARCHAR(36) NOT NULL,
    provider          VARCHAR(30) NOT NULL,
    state_hash        CHAR(64) NOT NULL,
    nonce             VARCHAR(128) NOT NULL,
    organization_name VARCHAR(150) NOT NULL,
    expires_at        DATETIME(6) NOT NULL,
    consumed_at       DATETIME(6) NULL,
    created_at        DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    UNIQUE KEY uq_oauth_signup_transactions_state (state_hash),
    KEY idx_oauth_signup_transactions_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
