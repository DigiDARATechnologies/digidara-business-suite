"""Evolve refresh_tokens in place; legacy secrets are scrubbed, never migrated."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        columns = {
            'token_hash': 'CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL',
            'family_id': 'CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL',
            'membership_id': 'INT NULL',
            'credential_version': 'CHAR(64) NULL',
            'rotated_at': 'DATETIME NULL',
            'revoked_at': 'DATETIME NULL',
            'reuse_detected_at': 'DATETIME NULL',
        }
        for name, definition in columns.items():
            cursor.execute("SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='refresh_tokens' AND COLUMN_NAME=%s", (name,))
            if not cursor.fetchone():
                cursor.execute(f'ALTER TABLE refresh_tokens ADD COLUMN {name} {definition}')
        cursor.execute("ALTER TABLE refresh_tokens MODIFY COLUMN token VARCHAR(512) NULL")
        for name, definition in (('uq_refresh_hash', 'UNIQUE INDEX uq_refresh_hash (token_hash)'),
                                 ('ix_refresh_family', 'INDEX ix_refresh_family (family_id)')):
            cursor.execute("SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='refresh_tokens' AND INDEX_NAME=%s", (name,))
            if not cursor.fetchone():
                cursor.execute(f'ALTER TABLE refresh_tokens ADD {definition}')
        cursor.execute("UPDATE refresh_tokens SET token=NULL, revoked_at=COALESCE(revoked_at,CURRENT_TIMESTAMP) WHERE token_hash IS NULL")
        # Security-event hooks cover existing password/account writers without
        # duplicating their business logic or adding a parallel credential model.
        triggers = {
            'people_session_user_revoke': '''AFTER UPDATE ON users FOR EACH ROW
                BEGIN
                    IF NOT (BINARY OLD.password_hash <=> BINARY NEW.password_hash) OR NEW.account_status <> 'Active' THEN
                        UPDATE refresh_tokens SET revoked_at=COALESCE(revoked_at,CURRENT_TIMESTAMP) WHERE user_id=NEW.id;
                    END IF;
                END''',
            'people_session_membership_revoke': '''AFTER UPDATE ON tenant_memberships FOR EACH ROW
                BEGIN
                    IF NEW.status <> 'ACTIVE' OR OLD.user_id <> NEW.user_id OR OLD.tenant_id <> NEW.tenant_id
                       OR NOT (OLD.employee_id <=> NEW.employee_id) THEN
                        UPDATE refresh_tokens SET revoked_at=COALESCE(revoked_at,CURRENT_TIMESTAMP) WHERE membership_id=OLD.id;
                    END IF;
                END''',
            'people_session_employee_revoke': '''AFTER UPDATE ON employees FOR EACH ROW
                BEGIN
                    IF NEW.status <> 'Active' OR OLD.tenant_id <> NEW.tenant_id THEN
                        UPDATE refresh_tokens rt JOIN tenant_memberships tm ON tm.id=rt.membership_id
                        SET rt.revoked_at=COALESCE(rt.revoked_at,CURRENT_TIMESTAMP)
                        WHERE tm.employee_id=OLD.id AND tm.tenant_id=OLD.tenant_id;
                    END IF;
                END''',
        }
        for name, definition in triggers.items():
            cursor.execute('SELECT 1 FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=DATABASE() AND TRIGGER_NAME=%s', (name,))
            if not cursor.fetchone():
                cursor.execute(f'CREATE TRIGGER {name} {definition}')
        conn.commit()
    finally:
        cursor.close()
