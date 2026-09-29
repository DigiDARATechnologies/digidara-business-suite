import os
import unittest
from unittest.mock import patch

import seed


class SeedAdminSafetyTests(unittest.TestCase):
    def test_seed_refuses_to_use_fallback_administrator_credentials(self):
        with patch.dict(
            os.environ,
            {"ADMIN_NAME": "", "ADMIN_EMAIL": "", "ADMIN_PASSWORD": ""},
            clear=False,
        ):
            self.assertEqual(2, seed.seed_admin())

    def test_seed_requires_every_administrator_value(self):
        with patch.dict(
            os.environ,
            {"ADMIN_NAME": "DigiDara Admin", "ADMIN_EMAIL": "admin@example.test", "ADMIN_PASSWORD": ""},
            clear=False,
        ):
            self.assertEqual(2, seed.seed_admin())

    @patch("app.database.db.init_db")
    @patch("app.database.db.get_db_connection")
    def test_existing_admin_is_not_reset_without_explicit_flag(self, get_connection, init_db):
        db = get_connection.return_value
        db.cursor.return_value.fetchone.return_value = {"id": 7}
        with patch.dict(
            os.environ,
            {
                "ADMIN_NAME": "DigiDara Admin",
                "ADMIN_EMAIL": "admin@example.test",
                "ADMIN_PASSWORD": "an-explicit-test-password",
            },
            clear=False,
        ):
            self.assertEqual(4, seed.seed_admin())

        init_db.assert_called_once_with()
        db.commit.assert_not_called()
        statements = [call.args[0] for call in db.cursor.return_value.execute.call_args_list]
        self.assertFalse(any(statement.lstrip().upper().startswith("UPDATE APP_USERS") for statement in statements))


if __name__ == "__main__":
    unittest.main()
