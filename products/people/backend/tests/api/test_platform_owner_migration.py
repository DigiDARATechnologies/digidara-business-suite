from importlib import import_module


class Cursor:
    def __init__(self, rows):
        self.rows = iter(rows)
        self.executed = []

    def execute(self, query, params=()):
        self.executed.append((" ".join(query.split()), params))

    def fetchone(self):
        return next(self.rows)

    def close(self):
        pass


class Connection:
    def __init__(self, rows):
        self.db_cursor = Cursor(rows)

    def cursor(self):
        return self.db_cursor


def test_existing_digidara_company_admin_is_promoted_once():
    migration = import_module("migrations.versions.021_platform_super_admin")
    connection = Connection([None, (42,)])
    migration.upgrade(connection)
    assert connection.db_cursor.executed[-1] == (
        "UPDATE tenant_memberships SET role='PLATFORM_SUPER_ADMIN' WHERE id=%s",
        (42,),
    )
    queries = [query for query, _ in connection.db_cursor.executed]
    assert queries[0] == "DROP TRIGGER IF EXISTS people_session_membership_revoke"
    assert queries[1].startswith("CREATE TRIGGER people_session_membership_revoke")


def test_existing_platform_owner_is_not_reassigned():
    migration = import_module("migrations.versions.021_platform_super_admin")
    connection = Connection([(7,)])
    migration.upgrade(connection)
    assert len(connection.db_cursor.executed) == 3
