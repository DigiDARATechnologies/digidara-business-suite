"""MySQL-backed proof for the tenant-scoped identity constraints (migration 015).

Runs against the same disposable MySQL used by the Phase A security tests:
``PHASE_A_MYSQL_TEST_PORT``. Proves, at the constraint level, that the same
work email and username may exist in two workspaces while in-workspace
duplicates remain impossible, and that slug-scoped login resolution returns
exactly one identity per workspace.
"""
import os

import mysql.connector
import pymysql
import pytest
from mysql.connector.errors import IntegrityError

from config import Config

# Captured at import time, before the autouse no-external-I/O guard patches the
# drivers: these tests exercise real SQL against a disposable MySQL only.
_CONNECT = mysql.connector.connect
_PYCONNECT = pymysql.connect
_SCHEMA_READY = False

SHARED = "john@company.com"
PASSWORD_HASH = "$2b$12$C6UzMDM.H6dfI/f/IKcEeO7ZBpEbF7uN0vLN0bGQ0O5Q0O5Q0O5Q0"


@pytest.fixture
def state(monkeypatch):
    global _SCHEMA_READY
    port = os.environ.get("PHASE_A_MYSQL_TEST_PORT")
    if not port:
        pytest.skip("Requires disposable MySQL: PHASE_A_MYSQL_TEST_PORT")
    db_user = os.environ.get("PHASE_A_MYSQL_TEST_USER", "root")
    db_password = os.environ.get("PHASE_A_MYSQL_TEST_PASSWORD", "phase-a-disposable-only")
    db_name = os.environ.get("PHASE_A_MYSQL_TEST_DATABASE", "people_phase_a_test")
    for name, value in dict(DB_HOST="127.0.0.1", DB_PORT=int(port), DB_USER=db_user,
                            DB_PASSWORD=db_password, DB_NAME=db_name).items():
        monkeypatch.setattr(Config, name, value)

    def connect(**kwargs):
        assert kwargs.get("host") == "127.0.0.1" and kwargs.get("port") == int(port)
        assert kwargs.get("database") == db_name
        return _CONNECT(**kwargs)

    monkeypatch.setattr(mysql.connector, "connect", connect)

    def pyconnect(**kwargs):
        assert kwargs.get("host") == "127.0.0.1" and kwargs.get("port") == int(port)
        assert kwargs.get("database") == db_name
        return _PYCONNECT(**kwargs)

    monkeypatch.setattr(pymysql, "connect", pyconnect)

    from db import get_db_connection, init_db
    from migrations.runner import run_migrations
    if not _SCHEMA_READY:
        init_db()
        run_migrations()
        run_migrations()  # every migration must be re-run safe
        _SCHEMA_READY = True

    def sql(query, params=(), rows=False):
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(query, params)
            result = cursor.fetchall() if rows else cursor.lastrowid
            conn.commit()
            return result
        finally:
            cursor.close()
            conn.close()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SHOW TABLES")
    tables = [row[0] for row in cursor.fetchall()]
    cursor.execute("SET FOREIGN_KEY_CHECKS=0")
    for table in tables:
        if table != "schema_migrations":
            cursor.execute(f"TRUNCATE TABLE `{table}`")
    cursor.execute("SET FOREIGN_KEY_CHECKS=1")
    conn.commit()
    cursor.close()
    conn.close()
    sql("INSERT INTO tenants (id,name,slug) VALUES (1,'A','tenant-a'),(2,'B','tenant-b')")
    yield sql


def test_same_email_can_exist_in_both_tenants(state):
    for tenant in (1, 2):
        state("INSERT INTO users (tenant_id,username,email,password_hash,role,account_status) "
              "VALUES (%s,%s,%s,%s,'Employee','Active')",
              (tenant, f"john.t{tenant}", SHARED, PASSWORD_HASH))
    rows = state("SELECT tenant_id FROM users WHERE email=%s ORDER BY tenant_id",
                 (SHARED,), rows=True)
    assert [row["tenant_id"] for row in rows] == [1, 2]


def test_same_username_can_exist_in_both_tenants(state):
    for tenant in (1, 2):
        state("INSERT INTO users (tenant_id,username,email,password_hash,role,account_status) "
              "VALUES (%s,%s,%s,%s,'Employee','Active')",
              (tenant, "john", f"john.t{tenant}@example.invalid", PASSWORD_HASH))
    rows = state("SELECT tenant_id FROM users WHERE username=%s ORDER BY tenant_id",
                 ("john",), rows=True)
    assert [row["tenant_id"] for row in rows] == [1, 2]


def test_duplicate_email_within_one_tenant_is_still_rejected(state):
    state("INSERT INTO users (tenant_id,username,email,password_hash,role,account_status) "
          "VALUES (1,'john.one',%s,%s,'Employee','Active')", (SHARED, PASSWORD_HASH))
    with pytest.raises(IntegrityError):
        state("INSERT INTO users (tenant_id,username,email,password_hash,role,account_status) "
              "VALUES (1,'john.two',%s,%s,'Employee','Active')", (SHARED, PASSWORD_HASH))


def test_employee_email_is_unique_per_tenant_only(state):
    for tenant in (1, 2):
        state("INSERT INTO employees (tenant_id,employee_number,first_name,last_name,email,status) "
              "VALUES (%s,1,'John','Worker',%s,'Active')", (tenant, SHARED))
    rows = state("SELECT tenant_id FROM employees WHERE email=%s ORDER BY tenant_id",
                 (SHARED,), rows=True)
    assert [row["tenant_id"] for row in rows] == [1, 2]
    with pytest.raises(IntegrityError):
        state("INSERT INTO employees (tenant_id,employee_number,first_name,last_name,email,status) "
              "VALUES (1,2,'Other','Worker',%s,'Active')", (SHARED,))


def test_slug_scoped_login_resolution_returns_one_identity_per_workspace(state):
    for tenant, username in ((1, "john.a"), (2, "john.b")):
        state("INSERT INTO users (tenant_id,username,email,password_hash,role,account_status) "
              "VALUES (%s,%s,%s,%s,'Employee','Active')", (tenant, username, SHARED, PASSWORD_HASH))
    for slug, username in (("tenant-a", "john.a"), ("tenant-b", "john.b")):
        rows = state(
            "SELECT u.username FROM users u JOIN tenants t ON t.id = u.tenant_id "
            "WHERE t.slug = %s AND (LOWER(u.email) = LOWER(%s) OR LOWER(u.username) = LOWER(%s))",
            (slug, SHARED, SHARED), rows=True)
        assert [row["username"] for row in rows] == [username]


def test_tenant_id_is_required_on_users_and_credentials(state):
    # tenant_id is NOT NULL with no default on both identity tables.
    with pytest.raises(mysql.connector.Error):
        state("INSERT INTO users (username,email,password_hash,role,account_status) "
              "VALUES ('orphan','orphan@example.invalid',%s,'Employee','Active')",
              (PASSWORD_HASH,))
    with pytest.raises(mysql.connector.Error):
        state("INSERT INTO employee_credentials (employee_id,username,password) "
              "VALUES (1,'orphan.cred','placeholder')")


def test_every_migration_is_idempotent(state):
    from migrations.runner import run_migrations, latest_version
    run_migrations()
    assert latest_version() >= "017_google_company_signup"
