"""Add account-bound reset challenges; legacy codes become unusable.

Columns are nullable/additive so old rows remain readable. Deploy before Phase A.
Rollback: retain additive columns; do not reactivate legacy plaintext reset codes.
"""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        for name, definition in (("challenge_id", "CHAR(64) NULL"),
                                 ("attempts", "INT NOT NULL DEFAULT 0")):
            cursor.execute("SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='password_resets' AND COLUMN_NAME=%s", (name,))
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE password_resets ADD COLUMN {name} {definition}")
        cursor.execute("SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='password_resets' AND INDEX_NAME='uq_reset_challenge'")
        if not cursor.fetchone():
            cursor.execute("CREATE UNIQUE INDEX uq_reset_challenge ON password_resets (challenge_id)")
        cursor.execute("UPDATE password_resets SET used=TRUE WHERE challenge_id IS NULL AND used=FALSE")
        conn.commit()
    finally:
        cursor.close()
