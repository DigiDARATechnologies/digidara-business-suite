import io
import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-lead-customization-secret-key"
os.environ["JWT_SECRET_KEY"] = "test-lead-customization-jwt-secret-key"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Customer, Lead, Tenant, User
from routes.leads import csv_active_option_key, csv_template_header, validate_csv_headers


class LeadCustomizationTestCase(unittest.TestCase):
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
        self.admin_a = User(name="Admin A", email="a@example.com", role="admin", is_active=1, tenant_id=1)
        self.admin_b = User(name="Admin B", email="b@example.com", role="admin", is_active=1, tenant_id=2)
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

    def config(self, headers):
        return self.client.get("/api/settings/lead-customization", headers=headers).get_json()

    def save_config_a(self):
        config = self.config(self.headers_a)
        config["form_fields"] = list(reversed(config["form_fields"]))
        for field in config["form_fields"]:
            if field["key"] == "service":
                field.update(label="Product Required", visible=False)
            if field["key"] == "assigned_to":
                field.update(required=False, visible=False)
        config["table_columns"][0]["label"] = "Prospect Name"
        config["sources"].append({"key": "referral_partner", "label": "Referral Partner", "active": True})
        config["statuses"] = list(reversed(config["statuses"]))
        response = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def test_configuration_is_tenant_scoped_and_order_persists(self):
        saved = self.save_config_a()
        self.assertEqual(self.config(self.headers_a)["form_fields"][0]["key"], saved["form_fields"][0]["key"])
        self.assertNotEqual(self.config(self.headers_b)["table_columns"][0]["label"], "Prospect Name")
        self.assertNotIn("referral_partner", {row["key"] for row in self.config(self.headers_b)["sources"]})

    def test_label_rename_does_not_change_stable_keys(self):
        config = self.config(self.headers_a)
        won = next(row for row in config["statuses"] if row["key"] == "won")
        won["label"] = "Customer Confirmed"
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config).get_json()
        self.assertEqual(next(row for row in saved["statuses"] if row["key"] == "won")["label"], "Customer Confirmed")

    def test_custom_pipeline_stage_is_saved_and_accepts_leads(self):
        config = self.config(self.headers_a)
        config["statuses"].insert(3, {"key": "proposal_sent", "label": "Proposal Sent"})
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(saved.status_code, 200, saved.get_json())
        self.assertIn("proposal_sent", {row["key"] for row in saved.get_json()["statuses"]})

        lead = Lead(
            tenant_id=1, name="Pipeline Lead", phone="9000000191", email="pipeline@example.com",
            city="CBE", notes="Proposal shared", service="Consulting", source="website", status="new",
        )
        db.session.add(lead)
        db.session.commit()
        moved = self.client.put(
            f"/api/leads/{lead.id}", headers=self.headers_a, json={"status": "proposal_sent"},
        )
        self.assertEqual(moved.status_code, 200, moved.get_json())
        self.assertEqual(moved.get_json()["status"], "proposal_sent")
        pipeline = self.client.get("/api/leads/pipeline", headers=self.headers_a).get_json()
        self.assertIn("proposal_sent", pipeline)
        self.assertEqual([row["id"] for row in pipeline["proposal_sent"]], [lead.id])

    def test_removing_pipeline_stage_moves_tenant_leads_to_new(self):
        config = self.config(self.headers_a)
        config["statuses"].append({"key": "demo_booked", "label": "Demo Booked"})
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config).get_json()
        tenant_lead = Lead(tenant_id=1, name="Tenant Lead", phone="9000000192", service="Demo", status="demo_booked")
        other_lead = Lead(tenant_id=2, name="Other Lead", phone="9000000193", service="Demo", status="demo_booked")
        db.session.add_all([tenant_lead, other_lead])
        db.session.commit()

        saved["statuses"] = [row for row in saved["statuses"] if row["key"] != "demo_booked"]
        removed = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=saved)
        self.assertEqual(removed.status_code, 200, removed.get_json())
        db.session.refresh(tenant_lead)
        db.session.refresh(other_lead)
        self.assertEqual(tenant_lead.status, "new")
        self.assertEqual(other_lead.status, "demo_booked")
        self.assertNotIn("demo_booked", {row["key"] for row in removed.get_json()["statuses"]})

    def test_hidden_field_value_is_preserved_and_lead_type_is_separate(self):
        self.save_config_a()
        lead = Lead(tenant_id=1, name="Lead", phone="9000000000", email="lead@example.com", city="CBE", notes="Need a software project", service="Software", company="Original Co", source="website", status="new")
        db.session.add(lead)
        db.session.commit()
        response = self.client.put(f"/api/leads/{lead.id}", headers=self.headers_a, json={"name": "Renamed Lead"})
        self.assertEqual(response.status_code, 200)
        db.session.refresh(lead)
        self.assertEqual(lead.company, "Original Co")
        self.assertNotEqual(lead.lead_category, lead.lead_type)

    def test_source_choices_include_zero_counts_and_custom_label(self):
        self.save_config_a()
        rows = self.client.get("/api/reports/owner-overview", headers=self.headers_a).get_json()["source_performance"]
        referral = next(row for row in rows if row["key"] == "referral_partner")
        self.assertEqual(referral["name"], "Referral Partner")
        self.assertEqual(referral["leads"], 0)

    def test_saved_source_is_returned_to_add_lead_options(self):
        self.save_config_a()
        response = self.client.get("/api/settings/lead-options", headers=self.headers_a)
        self.assertEqual(response.status_code, 200)
        sources = response.get_json()["lead_customization"]["sources"]
        self.assertIn("referral_partner", {row["key"] for row in sources if row["active"]})

    def test_csv_source_accepts_active_label_or_identifier(self):
        options = [
            {"key": "website", "label": "Website", "active": True},
            {"key": "referral_partner", "label": "Referral Partner", "active": True},
        ]
        self.assertEqual(csv_active_option_key("Website", options, 2, "Source"), "website")
        self.assertEqual(csv_active_option_key("referral_partner", options, 2, "Source"), "referral_partner")

    def test_csv_import_converts_source_label_to_stable_key(self):
        staff = User(name="Import Owner", email="owner@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        db.session.add(staff)
        db.session.commit()
        csv_data = (
            "name,phone,email,source,city,notes,assigned_to,qualification,course_name\n"
            "CSV Lead,9000000199,csv@example.com,Website,CBE,Interested,Import Owner,Graduate,Python\n"
        )

        response = self.client.post(
            "/api/leads/import",
            headers=self.headers_a,
            data={"form_key": "course_enquiry", "file": (io.BytesIO(csv_data.encode("utf-8")), "leads.csv")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 201, response.get_json())
        imported = Lead.query.filter_by(tenant_id=1, email="csv@example.com").one()
        self.assertEqual(imported.source, "website")
        self.assertEqual(imported.assigned_to, staff.id)
        listing = self.client.get("/api/leads/", headers=self.headers_a)
        listed = next(row for row in listing.get_json()["items"] if row["id"] == imported.id)
        self.assertEqual(listed["assigned_to"], staff.id)
        self.assertEqual(listed["assigned_name"], staff.name)

    def test_csv_import_requires_only_name_and_phone_and_defaults_missing_notes_to_warm(self):
        csv_data = "name,phone\nCSV Lead,9000000198\n"

        response = self.client.post(
            "/api/leads/import",
            headers=self.headers_a,
            data={"form_key": "course_enquiry", "file": (io.BytesIO(csv_data.encode("utf-8")), "leads.csv")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 201, response.get_json())
        imported = Lead.query.filter_by(tenant_id=1, phone="9000000198").one()
        self.assertEqual(imported.tag, "warm")
        self.assertEqual(imported.ai_score, 50)
        self.assertIsNone(imported.notes)

        updated = self.client.put(f"/api/leads/{imported.id}", headers=self.headers_a, json={"status": "won"})
        self.assertEqual(updated.status_code, 200, updated.get_json())
        self.assertEqual(updated.get_json()["status"], "won")
        self.assertIsNotNone(Customer.query.filter_by(tenant_id=1, lead_id=imported.id).first())

    def test_csv_import_uses_notes_to_classify_temperature(self):
        csv_data = "name,phone,notes\nCSV Lead,9000000197,I want to join immediately today\n"

        with patch("services.lead_scoring_service.classify_lead") as external_classifier:
            response = self.client.post(
                "/api/leads/import",
                headers=self.headers_a,
                data={"form_key": "course_enquiry", "file": (io.BytesIO(csv_data.encode("utf-8")), "leads.csv")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 201, response.get_json())
        external_classifier.assert_not_called()
        imported = Lead.query.filter_by(tenant_id=1, phone="9000000197").one()
        self.assertEqual(imported.tag, "hot")

    def test_csv_import_accepts_more_than_one_thousand_records(self):
        rows = ["name,phone"] + [f"CSV Lead {index},{7000000000 + index}" for index in range(1_001)]
        csv_data = "\n".join(rows) + "\n"

        response = self.client.post(
            "/api/leads/import",
            headers=self.headers_a,
            data={"form_key": "course_enquiry", "file": (io.BytesIO(csv_data.encode("utf-8")), "leads.csv")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 201, response.get_json())
        self.assertEqual(response.get_json()["created"], 1_001)
        self.assertEqual(Lead.query.filter_by(tenant_id=1).count(), 1_001)

    def test_csv_source_error_names_row_column_value_and_valid_options(self):
        options = [
            {"key": "website", "label": "Website", "active": True},
            {"key": "old_source", "label": "Old Source", "active": False},
        ]
        with self.assertRaisesRegex(
            ValueError,
            r"Row 2, column 'Source': \"Old Source\" is not an active option.*Website \(website\)",
        ):
            csv_active_option_key("Old Source", options, 2, "Source")

    def test_csv_headers_normalize_bom_and_whitespace(self):
        form = {"name": "Course", "fields": [
            {"key": "name", "label": "Name", "required": True, "visible": True, "active": True},
            {"key": "phone", "label": "Phone Number", "required": True, "visible": True, "active": True},
        ]}
        definitions = {field["key"]: field for field in form["fields"]}
        self.assertEqual(
            validate_csv_headers(["\ufeffname ", " phone"], definitions, form),
            ["name", "phone"],
        )

    def test_csv_headers_accept_downloaded_readable_headers_and_unique_labels(self):
        form = {"name": "Course", "fields": [
            {"key": "name", "label": "Name", "required": True, "visible": True, "active": True},
            {"key": "cf_course", "label": "Courses", "required": False, "visible": True, "active": True},
        ]}
        definitions = {field["key"]: field for field in form["fields"]}
        self.assertEqual(
            validate_csv_headers(["Name [name]", "Courses [cf_course]"], definitions, form),
            ["name", "cf_course"],
        )
        self.assertEqual(validate_csv_headers(["Name", "Courses"], definitions, form), ["name", "cf_course"])
        self.assertEqual(validate_csv_headers(["Name *", "Courses"], definitions, form), ["name", "cf_course"])

    def test_csv_template_download_uses_readable_headers_and_form_filename(self):
        response = self.client.get(
            "/api/leads/import-template",
            headers=self.headers_a,
            query_string={"form_key": "course_enquiry"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Disposition"], "attachment; filename=\"course_enquiry-lead-import-template.csv\"; filename*=UTF-8''course_enquiry-lead-import-template.csv")
        first_line = response.data.decode("utf-8-sig").splitlines()[0]
        self.assertIn(csv_template_header({"key": "name", "label": "Name", "required": True}), first_line)
        self.assertIn("Phone Number *", first_line)
        self.assertIn("Assigned Staff", first_line)
        self.assertNotIn("Assigned Staff *", first_line)
        self.assertNotIn("[name]", first_line)
        self.assertNotIn("[phone]", first_line)
        self.assertNotIn("[assigned_to]", first_line)
        self.assertNotIn(",,", first_line)

    def test_csv_template_uses_only_the_exact_selected_enabled_form(self):
        saved = self.client.put(
            "/api/settings/lead-customization",
            headers=self.headers_a,
            json=self.product_form(),
        )
        self.assertEqual(saved.status_code, 200, saved.get_json())

        course = self.client.get(
            "/api/leads/import-template",
            headers=self.headers_a,
            query_string={"form_key": "course_enquiry"},
        )
        product = self.client.get(
            "/api/leads/import-template",
            headers=self.headers_a,
            query_string={"form_key": "product_enquiry"},
        )
        unknown = self.client.get(
            "/api/leads/import-template",
            headers=self.headers_a,
            query_string={"form_key": "missing_form"},
        )

        self.assertEqual(course.status_code, 200)
        self.assertEqual(product.status_code, 200)
        self.assertEqual(unknown.status_code, 400)
        course_header = course.data.decode("utf-8-sig").splitlines()[0]
        product_header = product.data.decode("utf-8-sig").splitlines()[0]
        self.assertIn("Qualification", course_header)
        self.assertNotIn("Qualification *", course_header)
        self.assertNotIn("Company / Organization", course_header)
        self.assertIn("Company / Organization", product_header)
        self.assertNotIn("Qualification", product_header)
        self.assertNotIn("[", course_header)
        self.assertNotIn("[", product_header)

    def test_csv_header_error_lists_unsupported_and_allowed_fields(self):
        form = {"name": "course", "fields": [
            {"key": "name", "label": "Name", "required": True, "visible": True, "active": True},
            {"key": "phone", "label": "Phone Number", "required": True, "visible": True, "active": True},
        ]}
        definitions = {field["key"]: field for field in form["fields"]}
        with self.assertRaisesRegex(
            ValueError,
            r"Unsupported CSV header\(s\).*course_name.*Name \*.*Phone Number \*",
        ):
            validate_csv_headers(["name", "phone", "course_name"], definitions, form)

    def test_managed_lead_options_replace_saved_customization_snapshots(self):
        config = self.config(self.headers_a)
        self.assertEqual([form["key"] for form in config["forms"]], ["course_enquiry"])
        course_field = next(field for field in config["forms"][0]["fields"] if field["key"] == "course_name")
        self.assertEqual(course_field["options"], [])

        required_fields = [dict(field) for field in config["forms"][0]["fields"] if field["key"] in {
            "name", "phone", "email", "source", "status", "city", "notes", "lead_type",
        }]
        config["forms"].append({
            "key": "other_enquiries", "name": "Other Enquiries", "description": "Managed option test",
            "enabled": True, "kind": "generic", "is_default": False,
            "fields": required_fields + [
                {"key": "internship_name", "label": "Internship Name", "type": "select", "visible": True,
                 "required": False, "placeholder": "Select internship", "options": ["Stale internship"]},
                {"key": "business_requirement", "label": "Services", "type": "select", "visible": True,
                 "required": False, "placeholder": "Select service", "options": ["Stale service"]},
            ],
        })

        saved_options = self.client.put(
            "/api/settings/company",
            headers=self.headers_a,
            json={
                "course_name_options": "Data Analytics\nCloud Engineering",
                "internship_name_options": "AI Internship\nData Internship",
                "business_service_options": "AI Consulting\nWebsite Development",
            },
        )
        self.assertEqual(saved_options.status_code, 200)

        course_field["options"] = ["Stale local choice"]
        published = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(published.status_code, 200)
        published_config = published.get_json()
        managed_options = {
            field["key"]: field["options"]
            for form in published_config["forms"]
            for field in form["fields"]
            if field["key"] in {"course_name", "internship_name", "business_requirement"}
        }
        self.assertEqual(managed_options, {
            "course_name": ["Data Analytics", "Cloud Engineering"],
            "internship_name": ["AI Internship", "Data Internship"],
            "business_requirement": ["AI Consulting", "Website Development"],
        })

        changed_options = self.client.put(
            "/api/settings/company",
            headers=self.headers_a,
            json={
                "course_name_options": "Cybersecurity",
                "internship_name_options": "Security Internship",
                "business_service_options": "Security Audit",
            },
        )
        self.assertEqual(changed_options.status_code, 200)
        refreshed = self.client.get("/api/settings/lead-options", headers=self.headers_a).get_json()["lead_customization"]
        refreshed_options = {
            field["key"]: field["options"]
            for form in refreshed["forms"]
            for field in form["fields"]
            if field["key"] in {"course_name", "internship_name", "business_requirement"}
        }
        self.assertEqual(refreshed_options, {
            "course_name": ["Cybersecurity"],
            "internship_name": ["Security Internship"],
            "business_requirement": ["Security Audit"],
        })

    def test_dashboard_only_reports_successfully_classified_lead_types(self):
        db.session.add_all([
            Lead(tenant_id=1, name="Course Lead", phone="9000000201", service="Course", lead_type="Course Enquiry", lead_type_status="classified"),
            Lead(tenant_id=1, name="Pending Lead", phone="9000000202", service="Course", lead_type="Course Enquiry", lead_type_status="pending"),
            Lead(tenant_id=1, name="Failed Lead", phone="9000000203", service="Course", lead_type="Unclassified", lead_type_status="failed"),
            Lead(tenant_id=2, name="Other Tenant", phone="9000000204", service="Project", lead_type="Project Enquiry", lead_type_status="classified"),
        ])
        db.session.commit()

        data = self.client.get("/api/reports/owner-overview", headers=self.headers_a).get_json()

        self.assertEqual(data["classified_leads"], 1)
        self.assertEqual(data["lead_type_breakdown"], [{"name": "Course Enquiry", "leads": 1}])

    def test_renamed_won_still_converts(self):
        config = self.save_config_a()
        next(row for row in config["statuses"] if row["key"] == "won")["label"] = "Customer Confirmed"
        next(row for row in config["statuses"] if row["key"] == "lost")["label"] = "Not Proceeding"
        self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        lead = Lead(tenant_id=1, name="Winner", phone="9000000001", email="winner@example.com", city="CBE", notes="Ready to proceed", service="Consulting", source="website", status="new")
        db.session.add(lead)
        db.session.commit()
        response = self.client.put(f"/api/leads/{lead.id}", headers=self.headers_a, json={"status": "won"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(Customer.query.filter_by(tenant_id=1, lead_id=lead.id).first())
        listing = self.client.get("/api/leads/", headers=self.headers_a).get_json()
        listed = next(item for item in listing["items"] if item["id"] == lead.id)
        self.assertEqual(listed["status"], "won")
        overview = self.client.get("/api/leads/overview", headers=self.headers_a).get_json()
        self.assertEqual(overview["statuses"].get("won", 0), 1)
        pipeline = self.client.get("/api/leads/pipeline", headers=self.headers_a).get_json()
        self.assertEqual([item["id"] for item in pipeline["won"]], [lead.id])

    def test_stage_type_decides_why_lost_and_open_counts(self):
        config = self.config(self.headers_a)
        statuses = config["statuses"]
        self.assertEqual(next(row for row in statuses if row["key"] == "lost")["type"], "lost")
        # A tenant repurposed the old Lost stage as "Interested" and made it Open,
        # and added its own "Dropped" stage typed Lost.
        next(row for row in statuses if row["key"] == "lost").update(label="Interested", type="open")
        statuses.append({"key": "dropped", "label": "Dropped", "type": "lost"})
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(saved.status_code, 200, saved.get_data(as_text=True))
        types = {row["key"]: row["type"] for row in self.config(self.headers_a)["statuses"]}
        self.assertEqual((types["lost"], types["dropped"], types["won"], types["new"]), ("open", "lost", "won", "open"))

        lead = Lead(tenant_id=1, name="Typed", phone="9000000301", email="typed@example.com", city="CBE", notes="n", service="Consulting", source="website", status="new")
        db.session.add(lead)
        db.session.commit()
        moved = self.client.put(f"/api/leads/{lead.id}", headers=self.headers_a, json={"status": "lost"})
        self.assertEqual(moved.status_code, 200, moved.get_data(as_text=True))
        self.assertIsNone(moved.get_json()["lost_reason"])
        open_ids = [row["id"] for row in self.client.get("/api/leads/?stage=open", headers=self.headers_a).get_json()["items"]]
        self.assertIn(lead.id, open_ids)

        refused = self.client.put(f"/api/leads/{lead.id}", headers=self.headers_a, json={"status": "dropped"})
        self.assertEqual(refused.status_code, 400)
        self.assertIn("Why Lost", refused.get_json()["message"])
        dropped = self.client.put(f"/api/leads/{lead.id}", headers=self.headers_a, json={"status": "dropped", "lost_reason": "Timing issue"})
        self.assertEqual(dropped.status_code, 200, dropped.get_data(as_text=True))
        self.assertEqual(dropped.get_json()["lost_reason"], "Timing issue")
        open_ids = [row["id"] for row in self.client.get("/api/leads/?stage=open", headers=self.headers_a).get_json()["items"]]
        self.assertNotIn(lead.id, open_ids)

    def test_renamed_or_removed_lost_stage_does_not_require_why_lost(self):
        config = self.config(self.headers_a)
        for row in config["statuses"]:
            if row["key"] == "lost":
                row["label"] = "Interested"
                row.pop("type", None)  # saved before stage types existed
        self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        types = {row["key"]: row["type"] for row in self.config(self.headers_a)["statuses"]}
        self.assertEqual(types["lost"], "open")
        lead = Lead(tenant_id=1, name="Old", phone="9000000302", email="old@example.com", city="CBE", notes="n", service="Consulting", source="website", status="new")
        db.session.add(lead)
        db.session.commit()
        self.assertEqual(self.client.put(f"/api/leads/{lead.id}", headers=self.headers_a, json={"status": "lost"}).status_code, 200)

        # Stage removed entirely: a lead still on it is not asked Why Lost.
        config = self.config(self.headers_a)
        config["statuses"] = [row for row in config["statuses"] if row["key"] != "lost"]
        self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        response = self.client.put(f"/api/leads/{lead.id}", headers=self.headers_a, json={"notes": "edited"})
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))

    def product_form(self):
        config = self.config(self.headers_a)
        mandatory = [dict(field) for field in config["forms"][0]["fields"] if field["key"] in {
            "name", "phone", "email", "source", "status", "city", "notes", "lead_type",
        }]
        company = next(dict(field) for field in config["table_columns"] if field["key"] == "company")
        company.update(type="text", visible=True, required=False, placeholder="Organization", options=[])
        config["forms"].append({
            "key": "product_enquiry", "name": "Product Enquiry", "description": "Product sales form",
            "enabled": True, "kind": "generic", "is_default": False,
            "fields": mandatory + [company],
        })
        return config

    def create_product_lead(self, **changes):
        payload = {
            "lead_form_key": "product_enquiry", "name": "Product Buyer", "phone": "9000000010",
            "email": "buyer@example.com", "source": "website", "status": "new", "city": "Coimbatore",
            "notes": "Need fifty product seats", "company": "Original Company",
        }
        payload.update(changes)
        return self.client.post("/api/leads/", headers=self.headers_a, json=payload)

    def test_create_rename_enable_disable_and_tenant_isolation(self):
        config = self.product_form()
        product = config["forms"][-1]
        product["name"] = "Product Sales Enquiry"
        product["fields"] = list(reversed(product["fields"]))
        product["fields"][0]["label"] = "Customer Organization"
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(saved.status_code, 200)
        stored = next(form for form in saved.get_json()["forms"] if form["key"] == "product_enquiry")
        self.assertEqual(stored["name"], "Product Sales Enquiry")
        self.assertEqual(stored["fields"][0]["label"], "Customer Organization")
        self.assertNotIn("product_enquiry", {form["key"] for form in self.config(self.headers_b)["forms"]})
        stored["enabled"] = False
        config = saved.get_json()
        config["forms"] = [stored if form["key"] == stored["key"] else form for form in config["forms"]]
        disabled = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config).get_json()
        self.assertFalse(next(form for form in disabled["forms"] if form["key"] == "product_enquiry")["enabled"])

    def test_dashboard_categories_follow_enabled_tenant_forms(self):
        config = self.product_form()
        config["forms"].append({
            "key": "archived_enquiry", "name": "Archived Enquiry", "description": "Disabled form",
            "enabled": False, "kind": "generic", "is_default": False,
            "fields": [dict(field) for field in config["forms"][0]["fields"]],
        })
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(saved.status_code, 200, saved.get_json())
        self.assertEqual(self.create_product_lead().status_code, 201)

        rows = self.client.get("/api/reports/owner-overview", headers=self.headers_a).get_json()["category_performance"]

        self.assertEqual([row["form_key"] for row in rows], ["course_enquiry", "product_enquiry"])
        self.assertEqual([row["name"] for row in rows], ["Course", "Product Enquiry"])
        self.assertEqual([row["total"] for row in rows], [0, 1])

    def test_generic_form_creation_validation_and_history_after_disable(self):
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=self.product_form()).get_json()
        missing = self.create_product_lead(city="")
        self.assertEqual(missing.status_code, 400)
        created = self.create_product_lead()
        self.assertEqual(created.status_code, 201)
        lead_id = created.get_json()["id"]
        self.assertEqual(created.get_json()["lead_form_key"], "product_enquiry")
        self.assertEqual(created.get_json()["lead_category"], "generic")
        product = next(form for form in saved["forms"] if form["key"] == "product_enquiry")
        product["enabled"] = False
        self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=saved)
        self.assertEqual(self.create_product_lead(phone="9000000011").status_code, 400)
        edited = self.client.put(f"/api/leads/{lead_id}", headers=self.headers_a, json={"name": "Historical Product Buyer"})
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.get_json()["company"], "Original Company")
        filtered = self.client.get("/api/leads/?form_key=product_enquiry", headers=self.headers_a).get_json()
        self.assertEqual(filtered["total"], 1)

    def test_delete_form_preserves_records_and_stays_deleted_after_reload(self):
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=self.product_form()).get_json()
        created = self.create_product_lead().get_json()
        product = next(form for form in saved["forms"] if form["key"] == "product_enquiry")
        product["enabled"] = False

        response = self.client.delete(
            "/api/settings/lead-customization/forms/product_enquiry",
            headers=self.headers_a,
            json={"delete_data": False, "customization": saved},
        )

        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["deleted_leads"], 0)
        self.assertFalse(next(form for form in response.get_json()["configuration"]["forms"] if form["key"] == "product_enquiry")["enabled"])
        reloaded = self.config(self.headers_a)
        self.assertFalse(next(form for form in reloaded["forms"] if form["key"] == "product_enquiry")["enabled"])
        self.assertIsNotNone(db.session.get(Lead, created["id"]))

    def test_delete_form_and_data_is_tenant_scoped_and_permanent(self):
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=self.product_form()).get_json()
        created = self.create_product_lead().get_json()
        other = Lead(tenant_id=2, name="Other tenant product lead", phone="9000000099", service="Product", lead_form_key="product_enquiry")
        db.session.add(other)
        db.session.commit()
        other_id = other.id
        saved["forms"] = [form for form in saved["forms"] if form["key"] != "product_enquiry"]

        response = self.client.delete(
            "/api/settings/lead-customization/forms/product_enquiry",
            headers=self.headers_a,
            json={"delete_data": True, "customization": saved},
        )

        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["deleted_leads"], 1)
        self.assertNotIn("product_enquiry", {form["key"] for form in self.config(self.headers_a)["forms"]})
        self.assertIsNone(db.session.get(Lead, created["id"]))
        self.assertIsNotNone(db.session.get(Lead, other_id))

    def test_new_generic_forms_preserve_seven_mandatory_fields(self):
        config = self.config(self.headers_a)
        config["forms"].append({
            "key": "minimal_form", "name": "Minimal Form", "description": "",
            "enabled": True, "kind": "generic", "is_default": False,
            "fields": [{"key": "name", "label": "Name", "type": "text", "visible": True, "required": True, "options": []}],
        })

        response = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)

        self.assertEqual(response.status_code, 200, response.get_json())
        form = next(item for item in response.get_json()["forms"] if item["key"] == "minimal_form")
        mandatory = {"name", "phone", "email", "source", "status", "city", "notes"}
        self.assertTrue(mandatory.issubset({field["key"] for field in form["fields"]}))
        self.assertTrue(all(field["required"] for field in form["fields"] if field["key"] in mandatory))

    def test_hidden_or_removed_field_value_is_not_deleted(self):
        config = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=self.product_form()).get_json()
        created = self.create_product_lead().get_json()
        product = next(form for form in config["forms"] if form["key"] == "product_enquiry")
        product["fields"] = [field for field in product["fields"] if field["key"] != "company"]
        self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        updated = self.client.put(f"/api/leads/{created['id']}", headers=self.headers_a, json={"name": "Updated"})
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["company"], "Original Company")

    def test_default_course_form_preserves_specialized_mapping(self):
        staff = User(name="Staff", email="staff@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        db.session.add(staff)
        db.session.commit()
        response = self.client.post("/api/leads/", headers=self.headers_a, json={
            "lead_form_key": "course_enquiry", "name": "Learner", "phone": "9000000020",
            "email": "learner@example.com", "source": "website", "city": "Chennai",
            "notes": "Interested in GenAI", "assigned_to": staff.id, "qualification": "Graduate",
            "course_name": "GenAI Course",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["status"], "new")
        self.assertEqual(response.get_json()["lead_category"], "course")
        self.assertEqual(response.get_json()["service"], "GenAI Course")

    def test_course_industry_is_preserved_in_create_detail_and_update(self):
        staff = User(name="Course Staff", email="course.staff@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        db.session.add(staff)
        db.session.commit()

        config = self.config(self.headers_a)
        course_form = next(form for form in config["forms"] if form["key"] == "course_enquiry")
        course_form["fields"].append({
            "key": "industry", "label": "Industry", "type": "text", "visible": True,
            "required": False, "placeholder": "Example: Education", "options": [],
        })
        saved = self.client.put("/api/settings/lead-customization", headers=self.headers_a, json=config)
        self.assertEqual(saved.status_code, 200)

        created = self.client.post("/api/leads/", headers=self.headers_a, json={
            "lead_form_key": "course_enquiry", "name": "Industry Learner", "phone": "9000000021",
            "email": "industry@example.com", "source": "website", "city": "Chennai",
            "notes": "Needs an industry-focused course", "assigned_to": staff.id,
            "qualification": "Graduate", "course_name": "GenAI Course", "industry": "Education",
        })
        self.assertEqual(created.status_code, 201)
        lead_id = created.get_json()["id"]
        self.assertEqual(created.get_json()["industry"], "Education")

        detail = self.client.get(f"/api/leads/{lead_id}", headers=self.headers_a)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.get_json()["industry"], "Education")

        updated = self.client.put(
            f"/api/leads/{lead_id}", headers=self.headers_a, json={"industry": "Technology"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["industry"], "Technology")


if __name__ == "__main__":
    unittest.main()
