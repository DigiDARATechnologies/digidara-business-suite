import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-report-scoping-secret"
os.environ["JWT_SECRET_KEY"] = "test-report-scoping-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import ActivityLog, Customer, Lead, RolePermission, Task, Tenant, User


class ReportScopingTestCase(unittest.TestCase):
    """Staff must only see their own assigned data in every report endpoint.

    Admins legitimately aggregate across the whole company; staff must never
    receive another staff member's leads, customers, tasks or activities.
    """

    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()

        self.admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin.set_password("Admin@1234")
        self.staff_a = User(name="Staff A", email="a@example.com", role="staff", is_active=1, tenant_id=1)
        self.staff_a.set_password("Staff@1234")
        self.staff_b = User(name="Staff B", email="b@example.com", role="staff", is_active=1, tenant_id=1)
        self.staff_b.set_password("Staff@1234")
        db.session.add_all([self.admin, self.staff_a, self.staff_b])
        # Grant the staff role report visibility so the scoping logic itself is
        # exercised (by default the staff role cannot view reports at all).
        db.session.add_all([
            RolePermission(tenant_id=1, role="staff", page_key="reports", action="view", allowed=1),
            RolePermission(tenant_id=1, role="staff", page_key="reports", action="export", allowed=1),
        ])
        db.session.commit()

        # Staff A's data: two leads (one won), one customer, one task, one activity.
        self.lead_a1 = Lead(name="A Lead One", phone="9000000001", service="Course", tag="hot",
                            status="won", source="website", deal_value=100, assigned_to=self.staff_a.id, tenant_id=1)
        self.lead_a2 = Lead(name="A Lead Two", phone="9000000002", service="Internship", tag="warm",
                            status="new", source="chatbot", assigned_to=self.staff_a.id, tenant_id=1)
        # Staff B's restricted data.
        self.lead_b1 = Lead(name="B Lead One", phone="9000000003", service="Course", tag="cold",
                            status="won", source="website", deal_value=500, assigned_to=self.staff_b.id, tenant_id=1)
        db.session.add_all([self.lead_a1, self.lead_a2, self.lead_b1])
        db.session.commit()

        self.customer_a = Customer(lead_id=self.lead_a1.id, name="A Customer", phone="9000000001",
                                   service="Course", value=100, assigned_to=self.staff_a.id, tenant_id=1)
        self.customer_b = Customer(lead_id=self.lead_b1.id, name="B Customer", phone="9000000003",
                                   service="Course", value=500, assigned_to=self.staff_b.id, tenant_id=1)
        db.session.add_all([self.customer_a, self.customer_b])

        self.task_a = Task(title="A task", assigned_to=self.staff_a.id, status="pending", tenant_id=1)
        self.task_b = Task(title="B task", assigned_to=self.staff_b.id, status="pending", tenant_id=1)
        db.session.add_all([self.task_a, self.task_b])
        db.session.flush()

        self.activity_a = ActivityLog(user_id=self.staff_a.id, action="a_private_action",
                                      entity_type="lead", entity_id=self.lead_a1.id, entity_name="A Lead One", tenant_id=1)
        self.activity_b = ActivityLog(user_id=self.staff_b.id, action="b_private_action",
                                      entity_type="lead", entity_id=self.lead_b1.id, entity_name="B Lead One", tenant_id=1)
        db.session.add_all([self.activity_a, self.activity_b])
        db.session.commit()

        self.client = self.app.test_client()
        self.admin_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}
        self.staff_a_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.staff_a.id))}"}
        self.staff_b_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.staff_b.id))}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    # --- owner-overview / owner-report ------------------------------------

    def test_owner_overview_scopes_lead_counts(self):
        admin = self.client.get("/api/reports/owner-overview", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/owner-overview", headers=self.staff_a_headers).get_json()

        self.assertEqual(admin["total_leads"], 3)
        self.assertEqual(staff["total_leads"], 2)  # only A's leads
        self.assertEqual(staff["lost_leads"], 0)   # B's won lead is invisible to A

    def test_customer_export_requires_explicit_export_permission_and_is_scoped(self):
        denied = self.client.get("/api/customers/export", headers=self.staff_a_headers)
        self.assertEqual(denied.status_code, 403)

        db.session.add(RolePermission(tenant_id=1, role="staff", page_key="customers", action="export", allowed=1))
        self.customer_a.name = "=FORMULA()"
        db.session.commit()
        allowed = self.client.get("/api/customers/export", headers=self.staff_a_headers)
        body = allowed.get_data(as_text=True)
        self.assertEqual(allowed.status_code, 200)
        self.assertIn("'=FORMULA()", body)
        self.assertNotIn("B Customer", body)

    def test_owner_report_scopes_leads_and_employee_rows(self):
        admin = self.client.get("/api/reports/owner-report", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/owner-report", headers=self.staff_a_headers).get_json()

        self.assertEqual(admin["summary"]["leads"], 3)
        self.assertEqual({row["name"] for row in admin["employees"]}, {"Staff A", "Staff B"})

        self.assertEqual(staff["summary"]["leads"], 2)
        self.assertEqual([row["name"] for row in staff["employees"]], ["Staff A"])
        self.assertEqual(staff["summary"]["customers_total"], 1)
        self.assertEqual(sum(row["value"] for row in staff["customer_statuses"]), 1)
        self.assertEqual({row["name"] for row in staff["services"]}, {"Course", "Internship"})
        course = next(row for row in staff["services"] if row["name"] == "Course")
        self.assertEqual((course["leads"], course["customers"]), (1, 1))

    def test_owner_report_staff_cannot_see_other_staff_metrics(self):
        staff = self.client.get("/api/reports/owner-report", headers=self.staff_b_headers).get_json()

        self.assertEqual(staff["summary"]["leads"], 1)
        self.assertEqual(staff["summary"]["won"], 1)
        self.assertEqual(staff["employees"][0]["leads_won"], 1)  # only B's own win
        self.assertEqual(staff["summary"]["customers_total"], 1)

    def test_owner_report_isolated_to_the_signed_in_tenant(self):
        other_tenant = Tenant(name="Other Tenant", slug="other-tenant", status="active")
        db.session.add(other_tenant)
        db.session.flush()
        other_admin = User(name="Other Admin", email="other@example.com", role="admin", is_active=1, tenant_id=other_tenant.id)
        other_admin.set_password("Admin@1234")
        db.session.add(other_admin)
        db.session.flush()
        other_lead = Lead(name="Private Other Lead", phone="8000000001", service="Private Service", status="won", assigned_to=other_admin.id, tenant_id=other_tenant.id)
        db.session.add(other_lead)
        db.session.flush()
        db.session.add(Customer(lead_id=other_lead.id, name="Private Customer", phone="8000000001", service="Private Service", assigned_to=other_admin.id, tenant_id=other_tenant.id))
        db.session.commit()

        headers = {"Authorization": f"Bearer {create_access_token(identity=str(other_admin.id))}"}
        report = self.client.get("/api/reports/owner-report?period=all", headers=headers).get_json()

        self.assertEqual(report["summary"]["leads"], 1)
        self.assertEqual(report["summary"]["customers_total"], 1)
        self.assertEqual([row["name"] for row in report["services"]], ["Private Service"])
        self.assertNotIn("Course", {row["name"] for row in report["services"]})

    # --- trend / funnel / revenue / source ----------------------------------

    def test_monthly_trend_scopes_lead_counts(self):
        admin = self.client.get("/api/reports/monthly-trend", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/monthly-trend", headers=self.staff_a_headers).get_json()

        self.assertEqual(sum(row["leads"] for row in admin), 3)
        self.assertEqual(sum(row["leads"] for row in staff), 2)

    def test_pipeline_funnel_scopes_status_counts(self):
        admin = self.client.get("/api/reports/pipeline-funnel", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/pipeline-funnel", headers=self.staff_a_headers).get_json()

        admin_won = next(row["value"] for row in admin if row["name"] == "Won")
        staff_won = next(row["value"] for row in staff if row["name"] == "Won")
        self.assertEqual(admin_won, 2)
        self.assertEqual(staff_won, 1)  # B's won lead invisible to A

    def test_revenue_by_service_scopes_customers(self):
        admin = self.client.get("/api/reports/revenue-by-service", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/revenue-by-service", headers=self.staff_a_headers).get_json()

        self.assertEqual(sum(row["value"] for row in admin), 600)
        self.assertEqual(sum(row["value"] for row in staff), 100)

    def test_leads_by_source_scopes_counts(self):
        admin = self.client.get("/api/reports/leads-by-source", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/leads-by-source", headers=self.staff_a_headers).get_json()

        self.assertEqual(sum(row["count"] for row in admin), 3)
        self.assertEqual(sum(row["count"] for row in staff), 2)

    # --- source-conversions / activity / employee-performance ----------------

    def test_source_conversions_scopes_leads_and_customers(self):
        admin = self.client.get("/api/reports/source-conversions", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/source-conversions", headers=self.staff_a_headers).get_json()

        website_admin = next(row for row in admin["items"] if row["name"] == "website")
        website_staff = next(row for row in staff["items"] if row["name"] == "website")
        self.assertEqual(website_admin["leads"], 2)
        self.assertEqual(website_admin["revenue"], 600)
        self.assertEqual(website_staff["leads"], 1)
        self.assertEqual(website_staff["revenue"], 100)

    def test_activity_feed_staff_sees_only_own_actions(self):
        admin = self.client.get("/api/reports/activity", headers=self.admin_headers).get_json()
        staff_a = self.client.get("/api/reports/activity", headers=self.staff_a_headers).get_json()
        staff_b = self.client.get("/api/reports/activity", headers=self.staff_b_headers).get_json()

        admin_actions = {row["action"] for row in admin}
        self.assertIn("a_private_action", admin_actions)
        self.assertIn("b_private_action", admin_actions)

        self.assertEqual([row["action"] for row in staff_a], ["a_private_action"])
        self.assertEqual([row["action"] for row in staff_b], ["b_private_action"])

    def test_employee_performance_staff_sees_only_own_row(self):
        admin = self.client.get("/api/reports/employee-performance", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/employee-performance", headers=self.staff_a_headers).get_json()

        self.assertEqual({row["name"] for row in admin}, {"Staff A", "Staff B"})
        self.assertEqual([row["name"] for row in staff], ["Staff A"])
        self.assertEqual(staff[0]["leads_assigned"], 2)

    # --- summary / aging / lost reasons / category demand ----------------------

    def test_summary_scopes_leads_customers_and_tasks(self):
        admin = self.client.get("/api/reports/summary", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/summary", headers=self.staff_a_headers).get_json()

        self.assertEqual(admin["total_leads"], 3)
        self.assertEqual(admin["total_revenue"], 600)
        self.assertEqual(staff["total_leads"], 2)
        self.assertEqual(staff["total_revenue"], 100)

    def test_lead_aging_scopes_open_leads(self):
        admin = self.client.get("/api/reports/lead-aging", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/lead-aging", headers=self.staff_a_headers).get_json()

        self.assertEqual(sum(row["value"] for row in admin), 1)  # only A Lead Two is open
        self.assertEqual(sum(row["value"] for row in staff), 1)

    def test_lost_reasons_scopes_lost_leads(self):
        admin = self.client.get("/api/reports/lost-reasons", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/lost-reasons", headers=self.staff_a_headers).get_json()
        self.assertEqual(admin, [])
        self.assertEqual(staff, [])

    def test_category_demand_scopes_leads(self):
        admin = self.client.get("/api/reports/category-demand", headers=self.admin_headers).get_json()
        staff = self.client.get("/api/reports/category-demand", headers=self.staff_a_headers).get_json()

        self.assertEqual(sum(row["value"] for row in admin), 3)
        self.assertEqual(sum(row["value"] for row in staff), 2)


if __name__ == "__main__":
    unittest.main()
