import csv
import io
import os
import unittest
from datetime import date, timedelta

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-customer-export-secret-that-is-long"
os.environ["JWT_SECRET_KEY"] = "test-customer-export-jwt-secret-that-is-long"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Customer, Lead, Tenant, User
from routes.customers import customer_health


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
        staff = User(name="Harini", email="harini@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Password@123")
        db.session.add_all([admin, staff])
        db.session.flush()
        course = Lead(name="Course Lead", phone="9000000001", service="Python", lead_category="course", status="won", tenant_id=1)
        project = Lead(name="Project Lead", phone="9000000002", service="Website", lead_category="business", status="won", tenant_id=1)
        internships = [
            Lead(
                name=f"Internship Lead {index}", phone=f"900000001{index}", service="AI Internship",
                # Custom forms used to leave the legacy category as course. The
                # populated internship data must still drive customer segments.
                lead_category="course", lead_form_key="internship_enquiry",
                internship_name="AI Internship", status="won", tenant_id=1,
            )
            for index in range(4)
        ]
        db.session.add_all([course, project, *internships])
        db.session.flush()
        db.session.add_all([
            Customer(lead_id=course.id, name="Course Customer", phone=course.phone, service=course.service, status="active", assigned_to=staff.id, tenant_id=1),
            Customer(lead_id=project.id, name="Project Customer", phone=project.phone, service=project.service, status="inactive", tenant_id=1),
            *[
                Customer(lead_id=lead.id, name=f"Internship Customer {index}", phone=lead.phone, service=lead.service, status="active", tenant_id=1)
                for index, lead in enumerate(internships)
            ],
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

    def test_export_uses_assigned_staff_name_instead_of_internal_user_id(self):
        response = self.client.get("/api/customers/export", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(response.data.decode("utf-8-sig"))))
        course = next(row for row in rows if row["name"] == "Course Customer")
        project = next(row for row in rows if row["name"] == "Project Customer")
        self.assertEqual(course["Assigned Staff"], "Harini")
        self.assertEqual(project["Assigned Staff"], "Unassigned")
        self.assertNotIn("assigned_to", rows[0])

    def test_customer_health_changes_with_real_relationship_signals(self):
        lead = Lead.query.filter_by(name="Course Lead").one()
        engaged = Customer.query.filter_by(name="Course Customer").one()
        engaged.last_contact = date.today()
        engaged.rating = 5
        stale = Customer(
            lead_id=lead.id, name="Stale", phone="9000000099", service="Python",
            status="inactive", last_contact=date.today() - timedelta(days=90), tenant_id=1,
        )

        engaged_health = customer_health(engaged, lead, [], [object(), object()])
        stale_health = customer_health(stale, lead, [], [])

        self.assertGreater(engaged_health["score"], stale_health["score"])
        self.assertEqual(engaged_health["days_since_contact"], 0)
        self.assertEqual(stale_health["days_since_contact"], 90)

    def test_overview_and_filter_count_internships_from_form_details(self):
        overview = self.client.get("/api/customers/overview", headers=self.headers)

        self.assertEqual(overview.status_code, 200)
        self.assertEqual(overview.get_json()["total"], 6)
        self.assertEqual(overview.get_json()["inactive"], 1)
        self.assertEqual(
            overview.get_json()["total"],
            overview.get_json()["active"] + overview.get_json()["followup"] + overview.get_json()["inactive"],
        )
        self.assertEqual(overview.get_json()["segments"], {
            "academic": 5,
            "course": 1,
            "internship": 4,
            "project": 1,
        })

        filtered = self.client.get(
            "/api/customers/",
            query_string={"segment": "internship"},
            headers=self.headers,
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.get_json()["total"], 4)


if __name__ == "__main__":
    unittest.main()
