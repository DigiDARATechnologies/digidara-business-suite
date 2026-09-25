import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-database-safety-session-secret-long"
os.environ["JWT_SECRET_KEY"] = "test-database-safety-jwt-secret-different"

from app import create_app


class DatabaseSafetyTestCase(unittest.TestCase):
    def test_testing_app_rejects_persistent_database(self):
        with self.assertRaisesRegex(RuntimeError, "Refusing to start a testing app"):
            create_app({
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "mysql+pymysql://crm:secret@db/crm",
            })

    def test_testing_app_accepts_in_memory_sqlite(self):
        app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        })
        self.assertTrue(app.config["TESTING"])


if __name__ == "__main__":
    unittest.main()
