import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-customer-export-secret-that-is-long"
os.environ["JWT_SECRET_KEY"] = "test-customer-export-jwt-secret-that-is-long"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Customer, Lead, Tenant, User


class CustomerExportTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        admin.set_password("Password@123")
        db.session.add(admin)
        db.session.flush()
        course = Lead(name="Course Lead", phone="9000000001", service="Python", lead_category="course", status="won", tenant_id=1)
        project = Lead(name="Project Lead", phone="9000000002", service="Website", lead_category="client_project", status="won", tenant_id=1)
        db.session.add_all([course, project])
        db.session.flush()
        db.session.add_all([
            Customer(lead_id=course.id, name="Course Customer", phone=course.phone, service=course.service, status="active", tenant_id=1),
            Customer(lead_id=project.id, name="Project Customer", phone=project.phone, service=project.service, status="active", tenant_id=1),
        ])
        db.session.commit()
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(admin.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_export_is_tenant_scoped_and_matches_visible_filters(self):
        response = self.client.get(
            "/api/customers/export",
            query_string={"segment": "course", "search": "Course"},
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response.content_type)
        csv_text = response.data.decode("utf-8-sig")
        self.assertIn("Course Customer", csv_text)
        self.assertNotIn("Project Customer", csv_text)


if __name__ == "__main__":
    unittest.main()
