-- Forgot password: one-time reset links (only a SHA-256 of the token is
-- stored) and the time a user's password last changed, so sign-in tokens
-- issued before a reset stop working. Applied automatically by init_db() too.
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token_hash CHAR(64) NOT NULL,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_password_reset_token (token_hash),
    INDEX idx_password_reset_user (user_id)
);
ALTER TABLE app_users ADD COLUMN password_changed_at DATETIME NULL;
