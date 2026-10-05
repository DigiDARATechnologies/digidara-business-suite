"""Track whether a Google-linked user has chosen a People password."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""SELECT 1 FROM information_schema.COLUMNS
                          WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='users'
                            AND COLUMN_NAME='password_set_at'""")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE users ADD COLUMN password_set_at DATETIME NULL")
        # Password-only accounts keep their existing login path. Google-linked
        # accounts deliberately remain Google-only until a verified reset sets
        # a People password.
        cursor.execute("""UPDATE users u
                          LEFT JOIN user_identities identity_provider
                            ON identity_provider.tenant_id=u.tenant_id
                           AND identity_provider.user_id=u.id
                           AND identity_provider.provider='google'
                          SET u.password_set_at=COALESCE(u.password_set_at, CURRENT_TIMESTAMP)
                          WHERE identity_provider.id IS NULL""")
        conn.commit()
    finally:
        cursor.close()
