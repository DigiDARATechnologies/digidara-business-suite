"""Business-neutral tenant schema regression tests; isolated in-memory database."""
import json
import unittest
from unittest.mock import patch

from tests.test_lead_customization import LeadCustomizationTestCase
from extensions import db
from models import AIActionLog, CompanySettings, Customer, Lead, Task, User
from services.lead_customization_service import fresh_config, validate_config, validate_custom_values
from services.ai_tool_registry import execute_action, tenant_field_catalog
from services.workflow_service import conditions_match, execute_action as execute_workflow


def field(key="cf_service", **changes):
    return {"key": key, "label": "Service interest", "type": "select", "active": True, "visible": True, "required": False, "show_table": True, "show_filter": True, "show_detail": True, "use_for_categories": True, "options": [{"key": "opt_web", "label": "Website", "active": True}, {"key": "opt_design", "label": "Design", "active": True}], **changes}


class TenantFieldsTests(unittest.TestCase):
    tearDown = LeadCustomizationTestCase.tearDown
    config = LeadCustomizationTestCase.config

    def setUp(self):
        LeadCustomizationTestCase.setUp(self)
        for tenant_id in (1, 2):
            db.session.add(CompanySettings(tenant_id=tenant_id, lead_customization_json=json.dumps(fresh_config())))
        db.session.commit()
        for name in ("classify_and_apply_lead_type", "score_and_apply_lead", "rescore_if_changed", "send_lead_acknowledgement", "send_lead_assignment_notification", "send_customer_welcome"):
            mock = patch("routes.leads." + name)
            mock.start()
            self.addCleanup(mock.stop)

    def publish(self, fields, headers=None):
        headers = headers or self.headers_a
        config = self.config(headers)
        config["forms"][0]["fields"] += fields
        response = self.client.put("/api/settings/lead-customization", headers=headers, json=config)
        self.assertEqual(response.status_code, 200, response.get_json())
        return response.get_json()

    def create(self, values=None, headers=None):
        self._phone_counter = getattr(self, "_phone_counter", 0) + 1
        return self.client.post("/api/leads", headers=headers or self.headers_a, json={"name": "Example", "phone": str(9876543200 + self._phone_counter), "lead_form_key": "lead", "custom_fields": values or {}})

    def test_new_signup_and_basic_fields(self):
        fields = self.config(self.headers_a)["forms"][0]["fields"]
        self.assertEqual({row["key"] for row in fields}, {"name", "phone", "email", "source", "status", "assigned_to", "next_follow_up_date"})
        response = self.create()
        self.assertEqual(response.status_code, 201, response.get_json())
        self.assertEqual(response.get_json()["lead_category"], "generic")
        response = self.client.post("/api/auth/signup", json={"organization_name": "Neutral New Co", "full_name": "New Admin", "email": "new-neutral@example.com", "phone": "9876543211", "password": "LongPass123!", "password_confirmation": "LongPass123!", "accepted_terms": True})
        self.assertEqual(response.status_code, 201, response.get_json())
        settings = CompanySettings.query.filter(CompanySettings.tenant_id.notin_((1, 2))).first()
        self.assertTrue(json.loads(settings.lead_customization_json)["business_neutral"])
        self.assertEqual(settings.course_name_options, "")

    def test_tenant_isolation_and_record_scope(self):
        self.publish([field()])
        self.publish([field("cf_other", label="Different field")], self.headers_b)
        self.assertNotIn("cf_service", {row["key"] for row in self.config(self.headers_b)["forms"][0]["fields"]})
        self.assertEqual(self.create({"cf_service": "opt_web"}, self.headers_b).status_code, 400)
        created = self.create({"cf_service": "opt_web"}).get_json()
        self.assertEqual(self.client.get(f"/api/leads/{created['id']}", headers=self.headers_b).status_code, 404)
        self.assertEqual(self.client.get("/api/leads?cf_service=opt_web", headers=self.headers_b).status_code, 400)

    def test_rename_disable_and_archive_preserve_values(self):
        self.publish([field()])
        created = self.create({"cf_service": "opt_web"}).get_json()
        config = self.config(self.headers_a)
        custom = config["forms"][0]["fields"][-1]
        custom["label"] = "Renamed service"
        custom["options"][0].update(label="Web development", active=False)
        response = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(self.create({"cf_service": "opt_web"}).status_code, 400)
        response = self.client.put(f"/api/leads/{created['id']}", headers=self.headers_a, json={"cf_service": "opt_web", "name": "Renamed contact"})
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["cf_service"], "opt_web")
        export = self.client.get("/api/leads/export", headers=self.headers_a)
        self.assertIn("Web development", export.get_data(as_text=True))
        config["forms"][0]["fields"].pop()
        archived = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config).get_json()["forms"][0]["fields"][-1]
        self.assertFalse(archived["active"])
        self.assertEqual(self.client.get(f"/api/leads/{created['id']}", headers=self.headers_a).get_json()["cf_service"], "opt_web")

    def test_conditions_required_cycles_and_bad_values(self):
        requirement = field("cf_requirements", label="Requirements", type="textarea", options=[], required=True, use_for_categories=False, condition={"field": "cf_service", "operator": "equals", "value": "opt_web"})
        self.publish([field(), requirement])
        self.assertEqual(self.create({"cf_service": "opt_design"}).status_code, 201)
        self.assertEqual(self.create({"cf_service": "opt_web"}).status_code, 400)
        response = self.create({"cf_service": "opt_web", "cf_requirements": "A responsive site"})
        self.assertEqual(response.status_code, 201, response.get_json())
        designed = self.create({"cf_service": "opt_design"}).get_json()
        self.assertEqual(self.client.put(f"/api/leads/{designed['id']}", headers=self.headers_a, json={"custom_fields": {"cf_service": "opt_web"}}).status_code, 400)
        config = self.config(self.headers_a)
        config["forms"][0]["fields"][-2]["condition"] = {"field": "cf_requirements", "operator": "is_set"}
        self.assertEqual(self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config).status_code, 400)
        self.assertEqual(self.create({"cf_service": "invented"}).status_code, 400)

    def test_phone_search_ignores_country_code_and_leading_zero(self):
        # 13 Nov 2026: 961 of 1,229 live leads store 10-digit phones, so a
        # search typed as "+91 98654 79090" or "09865479090" found nothing.
        for name, phone in (("Ten Digit", "9865479091"), ("Plus Code", "+919865479092"), ("Bare Code", "919865479093")):
            response = self.client.post("/api/leads", headers=self.headers_a, json={"name": name, "phone": phone, "lead_form_key": "lead"})
            self.assertEqual(response.status_code, 201, response.get_json())
        cases = {
            "9865479091": "Ten Digit", "+91 98654 79091": "Ten Digit", "919865479091": "Ten Digit", "09865479091": "Ten Digit",
            "9865479092": "Plus Code", "+919865479092": "Plus Code", "0 98654 79092": "Plus Code",
            "9865479093": "Bare Code", "+91-98654-79093": "Bare Code",
        }
        for query, expected in cases.items():
            items = self.client.get("/api/leads", query_string={"search": query}, headers=self.headers_a).get_json()["items"]
            self.assertEqual([row["name"] for row in items], [expected], query)
        items = self.client.get("/api/leads", query_string={"search": "98654790"}, headers=self.headers_a).get_json()["items"]
        self.assertEqual(len(items), 3)

    def test_custom_filters_reports_workflows_and_chat_tools(self):
        self.publish([field()])
        created = self.create({"cf_service": "opt_web"}).get_json()
        response = self.client.get("/api/leads?cf_service=opt_web", headers=self.headers_a)
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["total"], 1)
        # Lead quick search is deliberately limited to the lead's own name or
        # phone; custom option labels remain available through their explicit
        # advanced filter instead of producing unrelated search matches.
        response = self.client.get("/api/leads?search=Website", headers=self.headers_a)
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["total"], 0)
        response = self.client.get("/api/leads?search=Example", headers=self.headers_a)
        self.assertEqual(response.get_json()["total"], 1)
        report = self.client.get("/api/reports/owner-report?period=all", headers=self.headers_a).get_json()
        self.assertEqual(report["categories"][0]["leads"], 1)
        lead = db.session.get(Lead, created["id"])
        self.assertTrue(conditions_match(lead, {"cf_service": "opt_web"}))
        with self.app.test_request_context():
            execute_workflow({"type": "set_custom_field", "field": "cf_service", "value": "opt_design"}, lead, self.admin_a)
        self.assertEqual(lead.to_dict()["cf_service"], "opt_design")
        action = AIActionLog(tool="lead_update", target_id=lead.id, payload=json.dumps({"custom_fields": {"cf_service": "opt_web"}}))
        execute_action(action, self.admin_a, 1)
        self.assertEqual(lead.to_dict()["cf_service"], "opt_web")
        action.payload = json.dumps({"custom_fields": {"cf_foreign": "value"}})
        with self.assertRaises(ValueError): execute_action(action, self.admin_a, 1)
        self.assertEqual(tenant_field_catalog(1)["lead_forms"][0]["fields"][-1]["options"][0]["key"], "opt_web")

    def test_customer_task_fields_defaults_and_admin_permissions(self):
        config = self.config(self.headers_a)
        config["entities"]["tasks"]["fields"] = [field("cf_effort", type="number", label="Effort", options=[], default=2, use_for_categories=False)]
        config["entities"]["customers"]["fields"] = [field("cf_contract", type="text", label="Contract", options=[], use_for_categories=False)]
        response = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(response.status_code, 200, response.get_json())
        task = self.client.post("/api/tasks", headers=self.headers_a, json={"title": "Follow up", "assigned_to": self.admin_a.id}).get_json()
        self.assertEqual(task["custom_fields"]["cf_effort"], 2)
        self.assertEqual(self.client.get("/api/tasks?cf_effort=2", headers=self.headers_a).get_json()[0]["id"], task["id"])
        self.assertEqual(self.client.put(f"/api/tasks/{task['id']}", headers=self.headers_a, json={"custom_fields": {"cf_effort": "NaN"}}).status_code, 400)
        lead = Lead(tenant_id=1, name="Won", phone="9876543210", service="General", status="won", lead_category="generic", lead_form_key="lead")
        db.session.add(lead); db.session.flush()
        customer = Customer(tenant_id=1, lead_id=lead.id, name=lead.name, phone=lead.phone, service="General")
        db.session.add(customer); db.session.commit()
        response = self.client.put(f"/api/customers/{customer.id}", headers=self.headers_a, json={
            "name": "Updated Customer", "phone": "9876543299", "email": "customer@example.com",
            "company": "Example Company", "service": "Managed service", "value": 12500,
            "status": "followup", "assigned_to": self.admin_a.id, "last_contact": "2026-10-19",
            "notes": "Database-backed relationship notes", "rating": 4,
            "custom_fields": {"cf_contract": "ABC"},
        })
        self.assertEqual(response.status_code, 200, response.get_json())
        saved = response.get_json()
        self.assertEqual(saved["name"], "Updated Customer")
        self.assertEqual(saved["phone"], "9876543299")
        self.assertEqual(saved["email"], "customer@example.com")
        self.assertEqual(saved["company"], "Example Company")
        self.assertEqual(saved["service"], "Managed service")
        self.assertEqual(saved["value"], 12500)
        self.assertEqual(saved["status"], "followup")
        self.assertEqual(saved["assigned_to"], self.admin_a.id)
        self.assertEqual(saved["last_contact"], "2026-10-19")
        self.assertEqual(saved["notes"], "Database-backed relationship notes")
        self.assertEqual(saved["rating"], 4)
        self.assertEqual(saved["custom_fields"]["cf_contract"], "ABC")
        partial = self.client.put(f"/api/customers/{customer.id}", headers=self.headers_a, json={"status": "active", "last_contact": None})
        self.assertEqual(partial.status_code, 200, partial.get_json())
        self.assertIsNone(partial.get_json()["last_contact"])
        self.assertEqual(partial.get_json()["custom_fields"]["cf_contract"], "ABC")
        self.assertIn("ABC", self.client.get("/api/customers/export", headers=self.headers_a).get_data(as_text=True))

    def test_legacy_config_not_overwritten(self):
        settings = CompanySettings.query.filter_by(tenant_id=2).first()
        settings.lead_customization_json = None
        settings.course_name_options = "Existing course"
        db.session.commit()
        config = self.config(self.headers_b)
        self.assertFalse(config.get("business_neutral", False))
        self.assertEqual(config["forms"][0]["kind"], "course")
        self.assertIn("Existing course", next(row for row in config["forms"][0]["fields"] if row["key"] == "course_name")["options"])


if __name__ == "__main__": unittest.main()
