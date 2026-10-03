"""Remove orphan Google identities and cascade them with user deletion.

Older installations could permanently delete a user while leaving the
``user_identities`` row behind.  That stale Google subject then prevented a
recreated employee from linking the same Google account.  Clean existing
orphans and make the database enforce the lifecycle from now on.
"""


def _has_user_fk(cursor):
    cursor.execute("""
        SELECT 1
        FROM information_schema.KEY_COLUMN_USAGE
        WHERE TABLE_SCHEMA=DATABASE()
          AND TABLE_NAME='user_identities'
          AND COLUMN_NAME='user_id'
          AND REFERENCED_TABLE_NAME='users'
          AND REFERENCED_COLUMN_NAME='id'
        LIMIT 1
    """)
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""
            DELETE identity
            FROM user_identities identity
            LEFT JOIN users user
              ON user.id=identity.user_id
             AND user.tenant_id=identity.tenant_id
            WHERE user.id IS NULL
        """)

        if not _has_user_fk(cursor):
            cursor.execute("""
                ALTER TABLE user_identities
                ADD CONSTRAINT fk_user_identities_user
                FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
            """)
    finally:
        cursor.close()
