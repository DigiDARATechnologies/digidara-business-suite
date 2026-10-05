"""Track whether a Google-linked user has chosen a People password."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""SELECT 1 FROM information_schema.COLUMNS
                          WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='users'
                            AND COLUMN_NAME='password_set_at'""")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE users ADD COLUMN password_set_at DATETIME NULL")
        # Do not backfill existing users here. Restored production databases
        # can retain legacy UPDATE triggers with a definer that is not present
        # in the disposable migration-gate account. More importantly, this
        # field represents a password explicitly chosen through a verified
        # People flow, not merely an existing password hash. Password-only
        # accounts keep their normal UI, while Google-linked accounts remain
        # Google-only until a verified reset or password update records it.
        conn.commit()
    finally:
        cursor.close()
