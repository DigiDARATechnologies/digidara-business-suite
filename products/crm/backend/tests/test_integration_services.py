import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-integration-secret-key-over-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-integration-jwt-key-over-32-bytes"

from app import create_app
from config import mysql_database_url
from extensions import db
from models import Integration, Tenant
from routes.communication import bot_db_connection
from routes.external_sources import website_db_connection
from services.email_service import email_credentials
from services.whatsapp_service import whatsapp_credentials


class IntegrationServiceTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            CRM_AGENCY_ID=2,
            SMTP_HOST="",
            SMTP_USER="",
            SMTP_PASS="",
            WHATSAPP_TOKEN="",
            WHATSAPP_PHONE_NUMBER_ID="",
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_whatsapp_credentials_are_loaded_from_active_agency_integration(self):
        db.session.add(Integration(
            name="WhatsApp",
            type="whatsapp",
            is_active=True,
            agency_id=2,
            config={
                "api_key": "test-api-key",
                "api_url": "https://graph.facebook.com/v19.0",
                "sender_number": "957554507448611",
            }, tenant_id=1,
        ))
        db.session.commit()

        token, sender, api_url = whatsapp_credentials()

        self.assertEqual(token, "test-api-key")
        self.assertEqual(sender, "957554507448611")
        self.assertEqual(api_url, "https://graph.facebook.com/v19.0")

    def test_gmail_credentials_are_loaded_and_app_password_spaces_are_removed(self):
        db.session.add(Integration(
            name="Gmail",
            type="email",
            is_active=True,
            agency_id=2,
            config={
                "use_tls": True,
                "smtp_host": "smtp.gmail.com",
                "smtp_port": 587,
                "from_email": "sender@example.com",
                "app_password": "abcd efgh ijkl mnop",
            }, tenant_id=1,
        ))
        db.session.commit()

        host, address, password, port, use_tls = email_credentials()

        self.assertEqual(host, "smtp.gmail.com")
        self.assertEqual(address, "sender@example.com")
        self.assertEqual(password, "abcdefghijklmnop")
        self.assertEqual(port, 587)
        self.assertTrue(use_tls)

    def test_integration_from_another_agency_is_not_used(self):
        db.session.add(Integration(
            name="WhatsApp",
            type="whatsapp",
            is_active=True,
            agency_id=99,
            config={"api_key": "wrong-agency", "sender_number": "123"}, tenant_id=1,
        ))
        db.session.commit()

        token, sender, _ = whatsapp_credentials()

        self.assertFalse(token)
        self.assertFalse(sender)

    def test_database_connections_do_not_fall_back_to_root(self):
        with patch.dict(os.environ, {"DB_USER": ""}):
            with self.assertRaisesRegex(RuntimeError, "DB_USER is required"):
                mysql_database_url()
        with patch.dict(os.environ, {"DB_USER": "crm_app", "DB_PASSWORD": ""}):
            with self.assertRaisesRegex(RuntimeError, "DB_PASSWORD is required"):
                mysql_database_url()
        with patch.dict(os.environ, {"BOT_DB_USER": "", "DB_USER": "root"}):
            with self.assertRaisesRegex(RuntimeError, "BOT_DB_USER is required"):
                bot_db_connection()
        with patch.dict(os.environ, {"BOT_DB_USER": "bot_reader", "BOT_DB_PASSWORD": "", "DB_PASSWORD": "shared-root-password"}):
            with self.assertRaisesRegex(RuntimeError, "BOT_DB_PASSWORD is required"):
                bot_db_connection()
        with patch.dict(os.environ, {"WEBSITE_DB_USER": "", "WEBSITE_DB_NAME": "website", "DB_USER": "root"}):
            with self.assertRaisesRegex(RuntimeError, "WEBSITE_DB_USER is required"):
                website_db_connection()
        with patch.dict(os.environ, {"WEBSITE_DB_USER": "website_reader", "WEBSITE_DB_PASSWORD": "", "WEBSITE_DB_NAME": "website", "DB_PASSWORD": "shared-root-password"}):
            with self.assertRaisesRegex(RuntimeError, "WEBSITE_DB_PASSWORD is required"):
                website_db_connection()


if __name__ == "__main__":
    unittest.main()
