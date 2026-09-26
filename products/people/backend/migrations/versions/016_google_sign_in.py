"""Google sign-in for invited users.

Three small tables:

* ``user_identities`` -- links a People user to a Google account (Google's
  stable ``sub``), per tenant. Created on the user's first Google sign-in,
  only when an administrator already created that user with the same verified
  email.
* ``oauth_login_transactions`` -- one row per "Continue with Google" click:
  hashed OAuth state, nonce, portal and optional workspace. Single use,
  expires after a few minutes.
* ``oauth_login_codes`` -- the one-time code the callback hands to the
  browser (in the URL fragment). The browser exchanges it once, within a
  minute, for the normal People session. Tokens never travel in a URL.

Rollback: DROP the three tables. No existing table is modified.
"""


def _table(cursor, name):
    cursor.execute("SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s", (name,))
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        if not _table(cursor, "user_identities"):
            cursor.execute("""
                CREATE TABLE user_identities (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    tenant_id BIGINT NOT NULL,
                    user_id INT NOT NULL,
                    provider VARCHAR(32) NOT NULL,
                    issuer VARCHAR(255) NOT NULL,
                    provider_subject VARCHAR(255) NOT NULL,
                    provider_email VARCHAR(255) NOT NULL,
                    email_verified TINYINT(1) NOT NULL DEFAULT 0,
                    last_login_at DATETIME NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_identity_subject (tenant_id, provider, issuer, provider_subject),
                    UNIQUE KEY uq_identity_user_provider (tenant_id, user_id, provider),
                    KEY idx_identity_user (user_id)
                )
            """)
        if not _table(cursor, "oauth_login_transactions"):
            cursor.execute("""
                CREATE TABLE oauth_login_transactions (
                    id CHAR(36) PRIMARY KEY,
                    provider VARCHAR(32) NOT NULL,
                    state_hash CHAR(64) NOT NULL,
                    nonce VARCHAR(128) NOT NULL,
                    portal VARCHAR(16) NOT NULL,
                    tenant_slug VARCHAR(190) NULL,
                    expires_at DATETIME NOT NULL,
                    consumed_at DATETIME NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_oauth_state (state_hash),
                    KEY idx_oauth_expires (expires_at)
                )
            """)
        if not _table(cursor, "oauth_login_codes"):
            cursor.execute("""
                CREATE TABLE oauth_login_codes (
                    code_hash CHAR(64) PRIMARY KEY,
                    user_id INT NOT NULL,
                    tenant_id BIGINT NOT NULL,
                    membership_id BIGINT NOT NULL,
                    portal VARCHAR(16) NOT NULL,
                    expires_at DATETIME NOT NULL,
                    consumed_at DATETIME NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    KEY idx_login_code_expires (expires_at)
                )
            """)
    finally:
        cursor.close()
