from importlib import import_module

import pytest


migration = import_module("migrations.versions.019_tenant_foreign_keys")


class Cursor:
    def __init__(self, existing_fks=(), orphans=None, nullable=()):
        self.existing_fks = set(existing_fks)
        self.orphans = orphans or {}
        self.nullable = set(nullable)
        self.executed = []
        self.result = None

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        table = params[0] if params else None
        if "information_schema.TABLES" in sql:
            self.result = (1,)
        elif "information_schema.COLUMNS" in sql:
            self.result = ("YES" if table in self.nullable else "NO", "bigint")
        elif "information_schema.KEY_COLUMN_USAGE" in sql:
            self.result = (1,) if table in self.existing_fks else None
        elif sql.startswith("SELECT COUNT(*)"):
            selected = sql.split("`")[1]
            self.result = (self.orphans.get(selected, 0),)
        else:
            self.result = None

    def fetchone(self):
        return self.result

    def close(self):
        pass


class Connection:
    def __init__(self, cursor):
        self.cursor_value = cursor

    def cursor(self):
        return self.cursor_value


def test_migration_covers_every_reported_table_and_adds_restricting_foreign_keys():
    cursor = Cursor()
    migration.upgrade(Connection(cursor))

    alters = [sql for sql, _ in cursor.executed if "ADD CONSTRAINT" in sql]
    expected = set(migration.REQUIRED_TENANT_TABLES + migration.OPTIONAL_TENANT_TABLES)
    assert len(migration.REQUIRED_TENANT_TABLES) == 22
    assert len(alters) == len(expected)
    assert {sql.split("`")[1] for sql in alters} == expected
    assert all("REFERENCES tenants(id) ON DELETE RESTRICT" in sql for sql in alters)


def test_migration_preflight_stops_before_any_ddl_when_an_orphan_exists():
    cursor = Cursor(orphans={"payments": 1})

    with pytest.raises(RuntimeError, match=r"payments.*1.*tenant row"):
        migration.upgrade(Connection(cursor))

    assert not any(sql.startswith("ALTER TABLE") for sql, _ in cursor.executed)


def test_migration_is_idempotent_and_preserves_intentionally_nullable_scopes():
    all_tables = migration.REQUIRED_TENANT_TABLES + migration.OPTIONAL_TENANT_TABLES
    cursor = Cursor(existing_fks=all_tables, nullable=migration.OPTIONAL_TENANT_TABLES)
    migration.upgrade(Connection(cursor))

    assert not any(sql.startswith("ALTER TABLE") for sql, _ in cursor.executed)
    optional_checks = [sql for sql, _ in cursor.executed if sql.startswith("SELECT COUNT(*)") and any(
        f"`{table}`" in sql for table in migration.OPTIONAL_TENANT_TABLES
    )]
    assert optional_checks
    assert all("child.tenant_id IS NOT NULL" in sql for sql in optional_checks)


def test_nullable_required_column_is_made_not_null_before_constraint():
    cursor = Cursor(nullable={"employees"})
    migration.upgrade(Connection(cursor))

    modifies = [sql for sql, _ in cursor.executed if "MODIFY tenant_id" in sql]
    assert modifies == ["ALTER TABLE `employees` MODIFY tenant_id bigint NOT NULL"]
