from importlib import import_module


class Cursor:
    def __init__(self, user_fk_exists=False):
        self.user_fk_exists = user_fk_exists
        self.executed = []

    def execute(self, query, params=()):
        self.executed.append((" ".join(query.split()), params))

    def fetchone(self):
        return (1,) if self.user_fk_exists else None

    def close(self):
        pass


class Connection:
    def __init__(self, user_fk_exists=False):
        self.db_cursor = Cursor(user_fk_exists)

    def cursor(self):
        return self.db_cursor


def test_migration_deletes_orphans_before_adding_cascade_fk():
    migration = import_module("migrations.versions.022_google_identity_user_fk")
    connection = Connection()

    migration.upgrade(connection)

    queries = [query for query, _ in connection.db_cursor.executed]
    assert queries[0].startswith("DELETE identity FROM user_identities identity")
    assert "user.tenant_id=identity.tenant_id" in queries[0]
    assert queries[-1].startswith("ALTER TABLE user_identities")
    assert "ON DELETE CASCADE" in queries[-1]


def test_migration_is_idempotent_when_user_fk_already_exists():
    migration = import_module("migrations.versions.022_google_identity_user_fk")
    connection = Connection(user_fk_exists=True)

    migration.upgrade(connection)

    queries = [query for query, _ in connection.db_cursor.executed]
    assert not any(query.startswith("ALTER TABLE") for query in queries)
