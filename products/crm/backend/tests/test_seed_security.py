import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-seed-session-secret-that-is-long-enough"
os.environ["JWT_SECRET_KEY"] = "test-seed-jwt-secret-that-is-separate-and-long"

from app import create_app
from extensions import db
from models import Tenant, User
from seed import bootstrap_password, ensure_initial_admin


class SeedSecurityTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_known_and_placeholder_passwords_are_rejected(self):
        for password in ("", "Admin@1234", "Emp@1234", "replace_with_a_password", "too-short"):
            with self.subTest(password=password):
                with self.assertRaises(RuntimeError):
                    bootstrap_password(password, "INITIAL_ADMIN_PASSWORD")

    def test_first_admin_requires_explicit_environment_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "INITIAL_ADMIN_EMAIL"):
                ensure_initial_admin()

    def test_first_admin_uses_a_unique_environment_password(self):
        values = {
            "INITIAL_ADMIN_NAME": "Secure Owner",
            "INITIAL_ADMIN_LOGIN_ID": "owner",
            "INITIAL_ADMIN_EMAIL": "owner@example.com",
            "INITIAL_ADMIN_PASSWORD": "Unique!Bootstrap#2026",
        }
        with patch.dict(os.environ, values, clear=True):
            admin = ensure_initial_admin()
            db.session.commit()

        self.assertEqual(admin.email, "owner@example.com")
        self.assertEqual(admin.login_id, "owner")
        self.assertTrue(admin.check_password(values["INITIAL_ADMIN_PASSWORD"]))
        self.assertNotEqual(admin.password_hash, values["INITIAL_ADMIN_PASSWORD"])

    def test_existing_admin_is_never_reset_by_seed_reruns(self):
        admin = User(
            tenant_id=1,
            name="Existing Owner",
            login_id="existing",
            email="existing@example.com",
            role="admin",
            is_active=1,
            otp_enabled=0,
        )
        admin.set_password("Existing!Private#2026")
        db.session.add(admin)
        db.session.commit()
        original_hash = admin.password_hash

        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(ensure_initial_admin().id, admin.id)

        self.assertEqual(admin.password_hash, original_hash)


if __name__ == "__main__":
    unittest.main()
