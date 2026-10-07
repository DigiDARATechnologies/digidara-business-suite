import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-employee-options-secret-key"
os.environ["JWT_SECRET_KEY"] = "test-employee-options-jwt-secret-key"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import CompanySettings, Tenant, User


class EmployeeOptionsTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, GROQ_API_KEY="")
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=1, name="Tenant A", slug="tenant-a", status="active"),
            Tenant(id=2, name="Tenant B", slug="tenant-b", status="active"),
        ])
        db.session.flush()
        self.admin_a = User(name="Admin A", email="admin-a@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin_b = User(name="Admin B", email="admin-b@example.com", role="admin", is_active=1, tenant_id=2)
        self.admin_a.set_password("Admin@1234")
        self.admin_b.set_password("Admin@1234")
        db.session.add_all([self.admin_a, self.admin_b])
        db.session.commit()
        self.client = self.app.test_client()
        self.headers_a = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin_a.id))}"}
        self.headers_b = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin_b.id))}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_defaults_are_available_and_updates_persist_per_tenant(self):
        defaults = self.client.get("/api/settings/employee-options", headers=self.headers_a)
        self.assertEqual(defaults.status_code, 200)
        self.assertIn("Coimbatore", defaults.get_json()["branches"])
        self.assertIn("Sales", defaults.get_json()["departments"])

        saved = self.client.put(
            "/api/settings/employee-options",
            headers=self.headers_a,
            json={"branches": ["Head Office", "Remote"], "departments": ["Sales", "Customer Success"]},
        )
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.get_json()["branches"], ["Head Office", "Remote"])
        self.assertEqual(saved.get_json()["departments"], ["Sales", "Customer Success"])

        db.session.expire_all()
        stored = CompanySettings.query.filter_by(tenant_id=1).one()
        self.assertEqual(stored.employee_branch_options, "Head Office\nRemote")
        self.assertEqual(stored.employee_department_options, "Sales\nCustomer Success")
        self.assertNotEqual(
            self.client.get("/api/settings/employee-options", headers=self.headers_b).get_json()["branches"],
            ["Head Office", "Remote"],
        )

    def test_duplicate_values_are_cleaned_and_last_option_cannot_be_deleted(self):
        cleaned = self.client.put(
            "/api/settings/employee-options",
            headers=self.headers_a,
            json={"branches": ["Chennai", " chennai ", "Remote"]},
        )
        self.assertEqual(cleaned.status_code, 200)
        self.assertEqual(cleaned.get_json()["branches"], ["Chennai", "Remote"])

        rejected = self.client.put(
            "/api/settings/employee-options",
            headers=self.headers_a,
            json={"departments": []},
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("at least one department", rejected.get_json()["message"].lower())


if __name__ == "__main__":
    unittest.main()
