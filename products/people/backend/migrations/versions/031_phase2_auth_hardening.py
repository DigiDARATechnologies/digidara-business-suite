"""Phase 2A: Password history tracking for password reuse prevention (last 5 passwords)."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS password_history (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_password_history_user (user_id, id),
                CONSTRAINT fk_password_history_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        conn.commit()
    finally:
        cursor.close()


def downgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("DROP TABLE IF EXISTS password_history")
        conn.commit()
    finally:
        cursor.close()
