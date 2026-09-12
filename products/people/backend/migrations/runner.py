import importlib
import pkgutil

from db import get_db_connection


def _versions():
    package = importlib.import_module("migrations.versions")
    names = sorted(
        item.name for item in pkgutil.iter_modules(package.__path__)
        if item.name[:3].isdigit()
    )
    return [(name, importlib.import_module(f"migrations.versions.{name}")) for name in names]


def latest_version():
    versions=_versions()
    if not versions: raise RuntimeError("No application migrations are installed")
    return versions[-1][0]


def run_migrations(connection=None):
    """Apply each migration once. Production deployments should run this before web startup."""
    owns_connection = connection is None
    conn = connection or get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(255) PRIMARY KEY,
                applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        conn.commit()
        cursor.execute("SELECT version FROM schema_migrations")
        applied = {row[0] for row in cursor.fetchall()}
        for version, module in _versions():
            if version in applied:
                continue
            try:
                module.upgrade(conn)
                cursor.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
                conn.commit()
            except Exception:
                conn.rollback()
                raise RuntimeError(f"Migration {version} failed")
        return True
    finally:
        cursor.close()
        if owns_connection:
            conn.close()


if __name__ == "__main__":
    run_migrations()
