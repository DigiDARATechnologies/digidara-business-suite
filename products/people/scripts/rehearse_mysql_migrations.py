"""Create an isolated local MySQL database and rehearse the full migration chain.

This utility refuses non-local hosts and database names without the dedicated test prefix.
It never drops or connects to the configured application database.
"""
import argparse
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND)

import mysql.connector
from config import Config

SAFE_PREFIX = "digidara_phase2a_rehearsal_"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default=f"{SAFE_PREFIX}20260903")
    args = parser.parse_args()
    host = str(Config.DB_HOST).lower()
    if host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Refusing migration rehearsal: configured MySQL host is not local")
    if not args.database.startswith(SAFE_PREFIX):
        raise SystemExit(f"Refusing unsafe database name; required prefix: {SAFE_PREFIX}")
    if args.database == Config.DB_NAME:
        raise SystemExit("Refusing to use the configured application database")

    admin = mysql.connector.connect(
        host=Config.DB_HOST, user=Config.DB_USER, password=Config.DB_PASSWORD, port=Config.DB_PORT
    )
    try:
        cursor = admin.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{args.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cursor.close()
    finally:
        admin.close()

    Config.DB_NAME = args.database
    from db import init_db, get_db_connection
    from migrations.runner import run_migrations

    init_db()
    run_migrations()
    run_migrations()  # idempotency check

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT VERSION()")
        version = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM tenants WHERE slug='digidara'")
        legacy_tenants = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM schema_migrations")
        migrations = cursor.fetchone()[0]
        checks = {}
        for table in (
            "employees", "attendance", "employee_checkins", "leave_requests", "payments", "payroll",
            "activity", "employee_documents", "resignation_requests", "notifications", "announcements",
            "events", "company_profile"
        ):
            cursor.execute(f"SELECT COUNT(*) FROM `{table}` WHERE tenant_id IS NULL")
            checks[table] = cursor.fetchone()[0]
        cursor.execute("""SELECT COUNT(*) FROM tenant_memberships tm
                          LEFT JOIN tenants t ON t.id=tm.tenant_id LEFT JOIN users u ON u.id=tm.user_id
                          WHERE t.id IS NULL OR u.id IS NULL""")
        orphan_memberships = cursor.fetchone()[0]
        print(f"database={args.database}")
        print(f"mysql_version={version}")
        print(f"applied_migrations={migrations}")
        print(f"legacy_tenant_count={legacy_tenants}")
        print(f"orphan_memberships={orphan_memberships}")
        print("null_tenant_counts=" + ",".join(f"{key}:{value}" for key, value in checks.items()))
        if legacy_tenants != 1 or orphan_memberships or any(checks.values()):
            raise SystemExit("Migration validation failed")
        print("result=PASS")
    finally:
        cursor.close(); conn.close()


if __name__ == "__main__":
    main()
