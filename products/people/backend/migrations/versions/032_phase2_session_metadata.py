"""Phase 2B: Session metadata for idle timeouts, device listing, and soft context binding."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        columns = {
            "last_activity_at": "DATETIME NULL",
            "user_agent_hash": "CHAR(64) NULL",
            "ip_prefix": "VARCHAR(64) NULL",
            "device_label": "VARCHAR(120) NULL",
        }
        for name, definition in columns.items():
            cursor.execute(
                "SELECT 1 FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='refresh_tokens' AND COLUMN_NAME=%s",
                (name,),
            )
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE refresh_tokens ADD COLUMN {name} {definition}")
        conn.commit()
    finally:
        cursor.close()


def downgrade(conn):
    cursor = conn.cursor()
    try:
        for name in ("device_label", "ip_prefix", "user_agent_hash", "last_activity_at"):
            cursor.execute(
                "SELECT 1 FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='refresh_tokens' AND COLUMN_NAME=%s",
                (name,),
            )
            if cursor.fetchone():
                cursor.execute(f"ALTER TABLE refresh_tokens DROP COLUMN {name}")
        conn.commit()
    finally:
        cursor.close()
