import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-lead-duplicate-secret-key"
os.environ["JWT_SECRET_KEY"] = "test-lead-duplicate-jwt-secret-key"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Lead, Tenant, User
from services.lead_identity_service import DuplicateLeadError, ensure_unique_lead_identity


class LeadDuplicateTestCase(unittest.TestCase):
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
        self.admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin.set_password("Admin@1234")
        self.staff = User(
            name="Harini", email="harini.staff@example.com", role="staff",
            is_active=1, tenant_id=1,
        )
        self.staff.set_password("Staff@1234")
        db.session.add_all([self.admin, self.staff])
        db.session.flush()
        self.first = Lead(
            tenant_id=1, name="Existing Lead", phone="90000 00001",
            email="Person@Example.com", service="Course", status="new",
            assigned_to=self.staff.id,
        )
        self.second = Lead(
            tenant_id=1, name="Second Lead", phone="9000000002",
            email="second@example.com", service="Course", status="new",
        )
        db.session.add_all([self.first, self.second])
        db.session.commit()
        self.client = self.app.test_client()
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_phone_format_variations_are_duplicates(self):
        candidate = Lead(tenant_id=1, name="Duplicate", phone="+91-90000-00001", service="Course")
        with self.assertRaises(DuplicateLeadError) as raised:
            ensure_unique_lead_identity(candidate)
        self.assertIn("Phone number is already used", str(raised.exception))
        self.assertIn("Existing Lead", str(raised.exception))

    def test_email_is_case_insensitive(self):
        candidate = Lead(
            tenant_id=1, name="Duplicate", phone="9000000099",
            email=" person@example.COM ", service="Course",
        )
        with self.assertRaises(DuplicateLeadError) as raised:
            ensure_unique_lead_identity(candidate)
        self.assertIn("Email address is already used", str(raised.exception))

    def test_same_contact_is_allowed_in_another_tenant(self):
        candidate = Lead(
            tenant_id=2, name="Other workspace", phone="+91 90000 00001",
            email="person@example.com", service="Course",
        )
        self.assertIs(candidate, ensure_unique_lead_identity(candidate))

    def test_lead_update_returns_friendly_conflict_without_saving(self):
        response = self.client.put(
            f"/api/leads/{self.second.id}", headers=self.headers,
            json={"phone": "+91 90000 00001"},
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn("Phone number is already used by Existing Lead", response.get_json()["message"])
        db.session.refresh(self.second)
        self.assertEqual(self.second.phone, "9000000002")

    def test_duplicate_rows_in_one_import_batch_are_rejected(self):
        first_row = Lead(tenant_id=1, name="CSV One", phone="8111111111", service="Course")
        second_row = Lead(tenant_id=1, name="CSV Two", phone="+91 81111 11111", service="Course")
        with self.assertRaises(DuplicateLeadError) as raised:
            ensure_unique_lead_identity(second_row, [first_row])
        self.assertIn("another row in this import", str(raised.exception))

    def test_lead_search_matches_only_name_or_phone(self):
        self.first.email = "harini@example.com"
        self.first.notes = "Harini owns this lead"
        named_match = Lead(
            tenant_id=1, name="Harini Customer", phone="81234 56789",
            email="customer@example.com", service="Course", status="new",
        )
        db.session.add(named_match)
        db.session.commit()

        response = self.client.get("/api/leads/?search=harini", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["total"], 1)
        self.assertEqual([row["id"] for row in payload["items"]], [named_match.id])

        response = self.client.get("/api/leads/?search=8123456789", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.get_json()["items"]], [named_match.id])

    def test_create_endpoint_rejects_duplicate_phone(self):
        response = self.client.post(
            "/api/leads/", headers=self.headers,
            json={
                "name": "Duplicate Lead",
                "phone": "+91-90000-00001",
                "email": "unique@example.com",
                "service": "Course",
                "source": "website",
                "assigned_to": self.staff.id,
            },
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn("Phone number is already used by Existing Lead", response.get_json()["message"])
        self.assertEqual(Lead.query.filter_by(tenant_id=1).count(), 2)


if __name__ == "__main__":
    unittest.main()
