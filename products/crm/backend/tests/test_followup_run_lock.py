import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from services.followup_run_lock import followup_run_lock, lock_name


class FollowupRunLockTests(unittest.TestCase):
    def mysql_engine(self, claim_result):
        engine = MagicMock()
        engine.dialect.name = "mysql"
        engine.url.database = "digidara_test"
        connection = engine.connect.return_value.__enter__.return_value
        connection.execute.return_value.scalar.return_value = claim_result
        return engine, connection

    def test_lock_is_held_for_whole_batch_and_released(self):
        engine, connection = self.mysql_engine(1)
        with followup_run_lock(engine) as acquired:
            self.assertTrue(acquired)
            self.assertEqual(connection.execute.call_count, 1)
        self.assertEqual(connection.execute.call_count, 2)
        self.assertEqual(connection.execute.call_args_list[0].args[1], {"name": lock_name(engine)})

    def test_competing_runner_does_not_release_other_runners_lock(self):
        engine, connection = self.mysql_engine(0)
        with followup_run_lock(engine) as acquired:
            self.assertFalse(acquired)
        self.assertEqual(connection.execute.call_count, 1)

    def test_exception_releases_lock(self):
        engine, connection = self.mysql_engine(1)
        with self.assertRaisesRegex(RuntimeError, "send failed"):
            with followup_run_lock(engine):
                raise RuntimeError("send failed")
        self.assertEqual(connection.execute.call_count, 2)

    def test_sqlite_test_engine_needs_no_mysql_lock(self):
        engine = SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))
        with followup_run_lock(engine) as acquired:
            self.assertTrue(acquired)

    def test_lock_name_is_database_scoped_and_within_mysql_limit(self):
        first, _ = self.mysql_engine(1)
        second, _ = self.mysql_engine(1)
        second.url.database = "another_crm"
        self.assertNotEqual(lock_name(first), lock_name(second))
        self.assertLessEqual(len(lock_name(first)), 64)


if __name__ == "__main__":
    unittest.main()
