"""Keep overlapping follow-up runners from sending the same batch."""

from contextlib import contextmanager
from hashlib import sha256

from sqlalchemy import text


LOCK_PREFIX = "digidara:ai-followups:"


def lock_name(engine):
    database = str(engine.url.database or "")
    return LOCK_PREFIX + sha256(database.encode("utf-8")).hexdigest()[:16]


@contextmanager
def followup_run_lock(engine):
    # SQLite is used by the unit tests; production MySQL provides the
    # connection-scoped lock across workers, hosts, and HTTP invocations.
    if engine.dialect.name != "mysql":
        yield True
        return

    name = lock_name(engine)
    with engine.connect() as connection:
        acquired = connection.execute(
            text("SELECT GET_LOCK(:name, 0)"), {"name": name}
        ).scalar() == 1
        try:
            yield acquired
        finally:
            if acquired:
                connection.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": name})
