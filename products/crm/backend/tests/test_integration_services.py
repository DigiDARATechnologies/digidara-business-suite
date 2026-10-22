import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-integration-secret-key-over-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-integration-jwt-key-over-32-bytes"

from app import create_app
from extensions import db
from models import Integration, Tenant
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

    def test_same_agency_email_integration_is_allowed_for_each_tenant(self):
        db.session.add(Tenant(id=2, name="Second Tenant", slug="second-tenant", status="active"))
        db.session.add_all([
            Integration(
                name="Gmail",
                type="email",
                is_active=True,
                agency_id=2,
                config={"from_email": "first@example.com"},
                tenant_id=1,
            ),
            Integration(
                name="Gmail",
                type="email",
                is_active=True,
                agency_id=2,
                config={"from_email": "second@example.com"},
                tenant_id=2,
            ),
        ])

        db.session.commit()

        self.assertEqual(Integration.query.filter_by(agency_id=2, type="email").count(), 2)

    def test_agency_gmail_is_the_system_fallback_for_an_unconfigured_tenant(self):
        db.session.add(Tenant(id=2, name="Second Tenant", slug="second-tenant", status="active"))
        db.session.add(Integration(
            name="Gmail",
            type="email",
            is_active=True,
            agency_id=2,
            config={
                "smtp_host": "smtp.gmail.com",
                "smtp_port": 587,
                "from_email": "system@example.com",
                "app_password": "system app password",
            },
            tenant_id=1,
        ))
        db.session.commit()

        _, address, password, _, _ = email_credentials(2)

        self.assertEqual(address, "system@example.com")
        self.assertEqual(password, "systemapppassword")


if __name__ == "__main__":
    unittest.main()
