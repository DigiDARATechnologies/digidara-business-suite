"""Cheap database/schema readiness checks without request-time DDL."""
from migrations.runner import latest_version


def check(connection_factory):
    conn=cursor=None
    try:
        conn=connection_factory(); cursor=conn.cursor()
        cursor.execute("SELECT 1"); cursor.fetchone()
        cursor.execute("SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='schema_migrations'")
        if not cursor.fetchone(): return False,"migration_ledger_missing"
        cursor.execute("SELECT 1 FROM schema_migrations WHERE version=%s",(latest_version(),))
        if not cursor.fetchone(): return False,"schema_outdated"
        return True,"ready"
    except Exception:
        return False,"database_unavailable"
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

