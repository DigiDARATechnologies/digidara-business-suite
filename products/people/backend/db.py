import mysql.connector
import sys
from config import Config

def get_db_connection():
    try:
        # Create a new connection each time this is called
        return mysql.connector.connect(
            host=Config.DB_HOST,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            port=Config.DB_PORT
        )
    except mysql.connector.Error as err:
        print("MySQL connection unavailable; check database configuration")
        raise

def init_db():
    """Compatibility entry point: migrate first, then optionally seed the first admin."""
    from migrations.runner import run_migrations
    from services.initial_admin import provision_initial_admin
    run_migrations()
    provision_initial_admin()
