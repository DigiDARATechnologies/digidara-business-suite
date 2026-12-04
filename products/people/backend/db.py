import os
import mysql.connector
from config import Config


def get_db_connection():
    try:
        kwargs = {
            "host": Config.DB_HOST,
            "user": Config.DB_USER,
            "password": Config.DB_PASSWORD,
            "database": Config.DB_NAME,
            "port": Config.DB_PORT,
        }
        ssl_ca = os.environ.get("MYSQL_SSL_CA", "").strip()
        if ssl_ca:
            kwargs["ssl_ca"] = ssl_ca
            kwargs["ssl_verify_cert"] = True
            if os.environ.get("MYSQL_SSL_VERIFY_IDENTITY", "true").strip().lower() in ("1", "true", "yes"):
                kwargs["ssl_verify_identity"] = True
        return mysql.connector.connect(**kwargs)
    except mysql.connector.Error:
        print("MySQL connection unavailable; check database configuration")
        raise


def init_db():
    """Compatibility entry point: migrate first, then optionally seed the first admin."""
    from migrations.runner import run_migrations
    from services.initial_admin import provision_initial_admin
    run_migrations()
    provision_initial_admin()
