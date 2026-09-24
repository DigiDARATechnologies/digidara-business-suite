import base64
import os
import tempfile
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-document-storage-secret"
os.environ["JWT_SECRET_KEY"] = "test-document-storage-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Customer, CustomerDocument, Lead, Tenant, User


class CustomerDocumentStorageTestCase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            CUSTOMER_DOCUMENT_DIR=self.directory.name,
            CUSTOMER_DOCUMENT_MAX_BYTES=16,
            MAX_CONTENT_LENGTH=1024,
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        admin.set_password("Admin@1234")
        db.session.add(admin)
        db.session.flush()
        lead = Lead(name="Document Customer", phone="9000000701", service="Course", tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        customer = Customer(lead_id=lead.id, name="Document Customer", phone="9000000701", service="Course", tenant_id=1)
        db.session.add(customer)
        db.session.commit()
        self.customer_id = customer.id
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(admin.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()
        self.directory.cleanup()

    def upload(self, content, **overrides):
        data = {
            "file_name": "note.txt",
            "file_size": len(content),
            "content_base64": base64.b64encode(content).decode("ascii"),
        }
        data.update(overrides)
        return self.client.post(
            f"/api/customers/{self.customer_id}/documents",
            json=data,
            headers=self.headers,
        )

    def test_new_document_is_stored_outside_mysql_and_downloads(self):
        response = self.upload(b"private note")
        self.assertEqual(response.status_code, 201)
        document = CustomerDocument.query.one()
        self.assertIsNone(document.content_base64)
        self.assertRegex(document.storage_key, r"^[0-9a-f]{32}$")
        self.assertNotIn("storage_key", response.get_json())
        downloaded = self.client.get(
            f"/api/customers/{self.customer_id}/documents/{document.id}",
            headers=self.headers,
        )
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded.data, b"private note")

    def test_invalid_or_oversized_documents_are_rejected_without_persisting(self):
        self.assertEqual(self.upload(b"x" * 17).status_code, 413)
        self.assertEqual(self.upload(b"test", file_size=9).status_code, 400)
        self.assertEqual(self.upload(b"test", content_base64="!!!!").status_code, 400)
        self.assertEqual(CustomerDocument.query.count(), 0)
        self.assertEqual(os.listdir(self.directory.name), [])

    def test_legacy_database_document_still_downloads(self):
        legacy = CustomerDocument(
            tenant_id=1,
            customer_id=self.customer_id,
            file_name="old.txt",
            file_size=3,
            content_base64=base64.b64encode(b"old").decode("ascii"),
        )
        db.session.add(legacy)
        db.session.commit()
        response = self.client.get(
            f"/api/customers/{self.customer_id}/documents/{legacy.id}",
            headers=self.headers,
        )
        self.assertEqual(response.data, b"old")

    def test_global_request_limit_returns_json_413(self):
        response = self.client.post(
            "/api/auth/login", json={"email": "a" * 1200, "password": "x"},
        )
        self.assertEqual(response.status_code, 413)
        self.assertIn("message", response.get_json())


if __name__ == "__main__":
    unittest.main()
