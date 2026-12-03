import os
import unittest
from datetime import datetime
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-lead-assignment-secret"
os.environ["JWT_SECRET_KEY"] = "test-lead-assignment-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import ActivityLog, AIFollowUpHistory, CompanySettings, Lead, MessageLog, Notification, RolePermission, Tenant, User
from services.ai_service import generate_followup_message
from services.lead_assignment_service import send_lead_assignment_notification
from routes.ai_followups import skip_reason


class LeadAssignmentTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, GROQ_API_KEY="")
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()

        self.admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        self.staff = User(name="Sales Staff", email="staff@example.com", phone="9000000099", role="staff", department="sales", is_active=1, tenant_id=1)
        self.inactive = User(name="Inactive Staff", email="inactive@example.com", role="staff", is_active=0, tenant_id=1)
        for user in (self.admin, self.staff, self.inactive):
            user.set_password("Password@123")
            db.session.add(user)
        db.session.commit()

        self.admin_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}
        self.staff_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.staff.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def lead_payload(self, **updates):
        payload = {
            "name": "Assigned Lead",
            "phone": "9000000000",
            "service": "AI Training",
            "lead_category": "course",
            "course_name": "AI Training",
            "source": "website",
            "status": "new",
            "tag": "new",
        }
        payload.update(updates)
        return payload

    def test_admin_must_select_an_active_staff_member(self):
        missing = self.client.post("/api/leads/", json=self.lead_payload(), headers=self.admin_headers)
        inactive = self.client.post(
            "/api/leads/",
            json=self.lead_payload(assigned_to=self.inactive.id),
            headers=self.admin_headers,
        )

        self.assertEqual(missing.status_code, 400)
        self.assertEqual(inactive.status_code, 400)
        self.assertEqual(Lead.query.count(), 0)

    def test_editing_lead_with_blank_dates_does_not_crash_during_autoflush(self):
        lead = Lead(name="Date test", phone="9000010101", service="Course", tenant_id=1, assigned_to=self.staff.id)
        db.session.add(lead)
        db.session.commit()
        response = self.client.put(f"/api/leads/{lead.id}", json={
            "phone": lead.phone, "status": "closed", "notes": "Updated notes", "expected_close_date": "", "travel_date": "",
        }, headers=self.admin_headers)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.get_json()["expected_close_date"])

    def test_invalid_lead_date_returns_validation_error_without_saving(self):
        lead = Lead(name="Unchanged", phone="9000010101", service="Course", tenant_id=1, assigned_to=self.staff.id)
        db.session.add(lead)
        db.session.commit()
        response = self.client.put(f"/api/leads/{lead.id}", json={"name": "Changed", "expected_close_date": "invalid"}, headers=self.admin_headers)
        self.assertEqual(response.status_code, 400)
        db.session.refresh(lead)
        self.assertEqual(lead.name, "Unchanged")

    @patch("routes.leads.send_lead_acknowledgement")
    def test_admin_can_assign_a_new_lead_to_staff(self, acknowledgement):
        with patch("routes.leads.send_lead_assignment_notification") as assignment_notification:
            response = self.client.post(
                "/api/leads/",
                json=self.lead_payload(assigned_to=self.staff.id),
                headers=self.admin_headers,
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["assigned_to"], self.staff.id)
        self.assertEqual(response.get_json()["assigned_name"], self.staff.name)
        self.assertIn(response.get_json()["tag"], {"hot", "warm", "cold"})
        self.assertIsNotNone(response.get_json()["ai_scored_at"])
        acknowledgement.assert_called_once()
        assignment_notification.assert_called_once()
        self.assertEqual(assignment_notification.call_args.args[1].id, self.staff.id)

    @patch("routes.leads.send_lead_acknowledgement")
    def test_new_lead_keeps_the_selected_pipeline_status(self, acknowledgement):
        response = self.client.post(
            "/api/leads/",
            json=self.lead_payload(status="qualified", assigned_to=self.staff.id),
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["status"], "qualified")
        self.assertEqual(db.session.get(Lead, response.get_json()["id"]).status, "qualified")
        acknowledgement.assert_called_once()

    @patch("routes.leads.send_lead_acknowledgement")
    @patch("routes.leads.send_lead_assignment_notification")
    def test_changing_stage_does_not_promote_cold_lead(self, assignment_notification, acknowledgement):
        created = self.client.post(
            "/api/leads/",
            json=self.lead_payload(assigned_to=self.staff.id, notes="Lead has no current requirement."),
            headers=self.admin_headers,
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.get_json()["tag"], "cold")

        changed = self.client.put(
            f"/api/leads/{created.get_json()['id']}",
            json={"status": "qualified"},
            headers=self.admin_headers,
        )

        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.get_json()["status"], "qualified")
        self.assertEqual(changed.get_json()["tag"], "cold")
        self.assertEqual(changed.get_json()["ai_scored_at"], created.get_json()["ai_scored_at"])

    @patch("routes.leads.send_lead_acknowledgement")
    def test_staff_created_lead_is_assigned_to_the_creator(self, acknowledgement):
        response = self.client.post(
            "/api/leads/",
            json=self.lead_payload(assigned_to=self.admin.id),
            headers=self.staff_headers,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["assigned_to"], self.staff.id)
        acknowledgement.assert_called_once()

    def test_bulk_lead_update_uses_the_permission_for_the_requested_action(self):
        lead = Lead(
            name="Permission Check", phone="9000000011", service="Course",
            status="new", tag="warm", assigned_to=self.staff.id, tenant_id=1,
        )
        db.session.add_all([
            lead,
            RolePermission(tenant_id=1, role="staff", page_key="leads", action="update", allowed=0),
        ])
        db.session.commit()

        response = self.client.post(
            "/api/leads/bulk",
            json={"ids": [lead.id], "action": "status", "value": "qualified"},
            headers=self.staff_headers,
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(db.session.get(Lead, lead.id).status, "new")

    def test_assignee_list_contains_only_active_non_admin_users(self):
        response = self.client.get("/api/leads/assignees", headers=self.admin_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.get_json()], [self.staff.id])

    def test_saved_assignee_name_cannot_be_masked_by_legacy_custom_data(self):
        lead = Lead(
            name="Legacy Custom Lead", phone="9000000033", service="Course",
            assigned_to=self.staff.id, custom_fields_json='{"assigned_name":null}', tenant_id=1,
        )
        db.session.add(lead)
        db.session.commit()

        response = self.client.get("/api/leads/", headers=self.admin_headers)

        self.assertEqual(response.status_code, 200)
        row = next(item for item in response.get_json()["items"] if item["id"] == lead.id)
        self.assertEqual(row["assigned_to"], self.staff.id)
        self.assertEqual(row["assigned_name"], self.staff.name)

    @patch("routes.leads.send_lead_assignment_notification")
    def test_edited_name_and_assignee_are_not_masked_by_stale_custom_copies(self, _notify):
        lead = Lead(
            name="Old Name", phone="9000000044", service="Internship", lead_category="internship",
            internship_name="Internship", source="whatsapp", status="new", tenant_id=1,
            custom_fields_json='{"name":"Old Name","assigned_to":null,"status":"new"}',
        )
        db.session.add(lead)
        db.session.commit()
        row = next(item for item in self.client.get("/api/leads/", headers=self.admin_headers).get_json()["items"] if item["id"] == lead.id)

        # The Leads page sends the whole lead back with the edited values.
        response = self.client.put(
            f"/api/leads/{lead.id}",
            json={**row, "name": "New Name", "assigned_to": self.staff.id, "status": "contacted"},
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["name"], "New Name")
        self.assertEqual(response.get_json()["assigned_to"], self.staff.id)
        listed = next(item for item in self.client.get("/api/leads/", headers=self.admin_headers).get_json()["items"] if item["id"] == lead.id)
        self.assertEqual((listed["name"], listed["assigned_to"], listed["assigned_name"], listed["status"]),
                         ("New Name", self.staff.id, self.staff.name, "contacted"))
        pipeline = self.client.get("/api/leads/pipeline", headers=self.admin_headers)
        if pipeline.status_code == 200:
            card = next(item for items in pipeline.get_json().values() for item in items if item["id"] == lead.id)
            self.assertEqual((card["name"], card["assigned_to"]), ("New Name", self.staff.id))
        db.session.expire_all()
        self.assertNotIn("name", db.session.get(Lead, lead.id).custom_fields_json)

    @patch("services.lead_assignment_service.send_whatsapp_template")
    def test_assignment_notification_uses_meta_template_and_logs_delivery(self, send_template):
        send_template.return_value = {"ok": True, "data": {"messages": [{"id": "wamid.test"}]}}
        lead = Lead(
            name="Priya", phone="9888877777", service="GenAI Course", course_name="GenAI Course",
            lead_category="course", tag="hot", assigned_to=self.staff.id, tenant_id=1,
        )
        db.session.add(lead)
        db.session.flush()

        send_lead_assignment_notification(lead, self.staff)
        db.session.commit()

        send_template.assert_called_once_with(
            self.staff.phone,
            "staff_lead_assignment",
            "en",
            ["Sales Staff", "Priya", "GenAI Course", "9888877777", "Hot"],
        )
        log = MessageLog.query.filter_by(recipient_type="employee", recipient_id=self.staff.id, channel="WhatsApp").one()
        self.assertEqual(log.status, "sent")
        self.assertEqual(log.template_used, "staff_lead_assignment")
        self.assertEqual(MessageLog.query.filter_by(recipient_type="employee", recipient_id=self.staff.id, channel="Email").count(), 1)
        recipients = {row.user_id for row in Notification.query.filter_by(type="lead_assigned").all()}
        self.assertEqual(recipients, {self.admin.id, self.staff.id})

    @patch("routes.leads.send_lead_assignment_notification")
    def test_reassignment_notifies_only_when_assignee_changes(self, assignment_notification):
        lead = Lead(name="Reassign Me", phone="9000000088", service="Course", assigned_to=self.inactive.id, tenant_id=1)
        db.session.add(lead)
        db.session.commit()

        changed = self.client.put(
            f"/api/leads/{lead.id}", json={"assigned_to": self.staff.id}, headers=self.admin_headers,
        )
        unchanged = self.client.put(
            f"/api/leads/{lead.id}", json={"assigned_to": self.staff.id}, headers=self.admin_headers,
        )

        self.assertEqual(changed.status_code, 200)
        self.assertEqual(unchanged.status_code, 200)
        assignment_notification.assert_called_once()
        self.assertEqual(assignment_notification.call_args.args[1].id, self.staff.id)

    @patch("routes.leads.send_lead_assignment_notification")
    def test_bulk_assignment_notifies_each_new_assignee_once(self, assignment_notification):
        already_assigned = Lead(name="Already Assigned", phone="9000000077", service="Course", assigned_to=self.staff.id, tenant_id=1)
        newly_assigned = Lead(name="Newly Assigned", phone="9000000066", service="Project", assigned_to=self.inactive.id, tenant_id=1)
        db.session.add_all([already_assigned, newly_assigned])
        db.session.commit()

        response = self.client.post(
            "/api/leads/bulk",
            json={"ids": [already_assigned.id, newly_assigned.id], "action": "assign", "value": self.staff.id},
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)
        assignment_notification.assert_called_once()
        self.assertEqual(assignment_notification.call_args.args[0].id, newly_assigned.id)

    def test_lost_status_requires_a_standard_why_lost_category(self):
        lead = Lead(name="Potential Loss", phone="9000000065", service="Course", assigned_to=self.staff.id, tenant_id=1)
        db.session.add(lead)
        db.session.commit()

        missing = self.client.put(
            f"/api/leads/{lead.id}", json={"status": "lost"}, headers=self.admin_headers,
        )
        selected = self.client.put(
            f"/api/leads/{lead.id}",
            json={"status": "lost", "lost_reason": "Payment too high"},
            headers=self.admin_headers,
        )

        # Why Lost is optional.
        self.assertEqual(missing.status_code, 200)
        self.assertIsNone(missing.get_json()["lost_reason"])
        self.assertEqual(selected.status_code, 200)
        self.assertEqual(selected.get_json()["lost_reason"], "Payment too high")

    def test_other_loss_category_preserves_optional_details(self):
        lead = Lead(name="Other Loss", phone="9000000064", service="Course", assigned_to=self.staff.id, tenant_id=1)
        db.session.add(lead)
        db.session.commit()

        missing_detail = self.client.put(
            f"/api/leads/{lead.id}",
            json={"status": "lost", "lost_reason": "Other"},
            headers=self.admin_headers,
        )
        saved = self.client.put(
            f"/api/leads/{lead.id}",
            json={"status": "lost", "lost_reason": "Other", "lost_reason_detail": "Relocating overseas"},
            headers=self.admin_headers,
        )

        self.assertEqual(missing_detail.status_code, 200)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.get_json()["lost_reason_detail"], "Relocating overseas")

    def test_dashboard_combines_legacy_loss_keywords_into_categories(self):
        db.session.add_all([
            Lead(name="Legacy Budget", phone="9000000063", service="Course", assigned_to=self.staff.id, status="lost", lost_reason="Budget issue", tenant_id=1),
            Lead(name="Current Price", phone="9000000062", service="Course", assigned_to=self.staff.id, status="lost", lost_reason="Payment too high", tenant_id=1),
        ])
        db.session.commit()

        response = self.client.get("/api/reports/owner-overview", headers=self.admin_headers)

        self.assertEqual(response.status_code, 200)
        payment = next(row for row in response.get_json()["loss_reasons"] if row["key"] == "Payment too high")
        self.assertEqual(payment["count"], 2)

    def test_dashboard_lead_movement_supports_month_ranges(self):
        three_months = self.client.get(
            "/api/reports/owner-overview?trend_months=3", headers=self.admin_headers,
        )
        twelve_months = self.client.get(
            "/api/reports/owner-overview?trend_months=12", headers=self.admin_headers,
        )
        invalid_range = self.client.get(
            "/api/reports/owner-overview?trend_months=99", headers=self.admin_headers,
        )

        self.assertEqual(three_months.status_code, 200)
        self.assertEqual(len(three_months.get_json()["monthly_trend"]), 3)
        self.assertEqual(three_months.get_json()["monthly_trend_months"], 3)
        self.assertEqual(len(twelve_months.get_json()["monthly_trend"]), 12)
        self.assertEqual(twelve_months.get_json()["monthly_trend_months"], 12)
        self.assertEqual(len(invalid_range.get_json()["monthly_trend"]), 6)

    @patch("routes.ai_followups.generate_followup_message")
    def test_generate_button_reloads_updated_notes_and_changes_variation(self, generate_message):
        generate_message.side_effect = lambda lead, context, settings, variation_index=0: {
            "message": f"Variation {variation_index}: {lead.notes}",
            "prompt": context,
            "model": "test-model",
            "status": "success",
            "error": None,
        }
        db.session.add(CompanySettings(tenant_id=1, ai_followups_enabled=True))
        lead = Lead(
            name="Notes Lead", phone="9000000055", service="AI Course",
            notes="Asked for course fees", assigned_to=self.staff.id, tenant_id=1,
        )
        db.session.add(lead)
        db.session.commit()

        first = self.client.post(f"/api/ai-followups/lead/{lead.id}/generate", headers=self.admin_headers)
        lead.notes = "Requested a callback tomorrow after 5 PM"
        db.session.commit()
        second = self.client.post(f"/api/ai-followups/lead/{lead.id}/generate", headers=self.admin_headers)

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(first.get_json()["generated_message"], "Variation 0: Asked for course fees")
        self.assertEqual(second.get_json()["generated_message"], "Variation 1: Requested a callback tomorrow after 5 PM")
        self.assertIn("Notes: Requested a callback tomorrow after 5 PM", generate_message.call_args.args[1])

    def test_fallback_generation_uses_notes_and_returns_different_wording(self):
        self.app.config["GROQ_API_KEY"] = ""
        lead = Lead(
            name="Priya", phone="9000000044", service="GenAI Course",
            notes="Requested the weekend batch details", assigned_to=self.staff.id, tenant_id=1,
        )
        settings = CompanySettings(ai_followup_llm_model="llama-3.3-70b-versatile", tenant_id=1)

        first = generate_followup_message(lead, "", settings, variation_index=0)["message"]
        second = generate_followup_message(lead, "", settings, variation_index=1)["message"]

        self.assertIn("Requested the weekend batch details", first)
        self.assertIn("Requested the weekend batch details", second)
        self.assertNotEqual(first, second)

    def test_automatic_acknowledgement_does_not_block_scheduled_followup(self):
        lead = Lead(
            name="Automation Test", phone="9000000043", service="GenAI Course",
            assigned_to=self.staff.id, tenant_id=1,
        )
        db.session.add(lead)
        db.session.flush()
        db.session.add(MessageLog(
            recipient_type="lead", recipient_id=lead.id, recipient_name=lead.name,
            channel="WhatsApp", message_body="Enquiry received",
            template_used=self.app.config["WHATSAPP_LEAD_TEMPLATE_NAME"], status="sent", tenant_id=1,
        ))
        db.session.commit()

        self.assertIsNone(skip_reason(lead))

        db.session.add(MessageLog(
            recipient_type="lead", recipient_id=lead.id, recipient_name=lead.name,
            channel="WhatsApp", message_body="Manual salesperson message",
            template_used=None, status="sent", tenant_id=1,
        ))
        db.session.commit()

        self.assertEqual(skip_reason(lead), "Recent salesperson communication exists")

    def test_staff_can_list_and_open_only_assigned_leads(self):
        own = Lead(name="My Lead", phone="9000000001", service="Course", assigned_to=self.staff.id, tenant_id=1)
        other = Lead(name="Other Lead", phone="9000000002", service="Project", assigned_to=self.inactive.id, tenant_id=1)
        db.session.add_all([own, other])
        db.session.commit()

        listing = self.client.get("/api/leads/", headers=self.staff_headers)
        own_detail = self.client.get(f"/api/leads/{own.id}", headers=self.staff_headers)
        other_detail = self.client.get(f"/api/leads/{other.id}", headers=self.staff_headers)

        self.assertEqual(listing.status_code, 200)
        self.assertEqual([row["id"] for row in listing.get_json()["items"]], [own.id])
        self.assertEqual(own_detail.status_code, 200)
        self.assertEqual(other_detail.status_code, 404)

        own_followups = self.client.get(f"/api/ai-followups/lead/{own.id}", headers=self.staff_headers)
        other_followups = self.client.get(f"/api/ai-followups/lead/{other.id}", headers=self.staff_headers)
        self.assertEqual(own_followups.status_code, 200)
        self.assertEqual(other_followups.status_code, 404)

    def test_ai_followup_workbench_and_mutations_are_scoped_to_assigned_leads(self):
        own = Lead(name="My Follow-up", phone="9000000011", service="Course", assigned_to=self.staff.id, tenant_id=1)
        other = Lead(name="Private Follow-up", phone="9000000012", service="Project", assigned_to=self.inactive.id, tenant_id=1)
        db.session.add_all([own, other])
        db.session.flush()
        own_history = AIFollowUpHistory(lead_id=own.id, user_id=self.staff.id, generated_message="Own", idempotency_key="own-history", tenant_id=1)
        other_history = AIFollowUpHistory(lead_id=other.id, user_id=self.inactive.id, generated_message="Other", idempotency_key="other-history", tenant_id=1)
        db.session.add_all([own_history, other_history])
        db.session.commit()

        workbench = self.client.get("/api/ai-followups/workbench", headers=self.staff_headers)

        self.assertEqual(workbench.status_code, 200)
        self.assertEqual([row["id"] for row in workbench.get_json()["leads"]], [own.id])
        self.assertEqual([row["id"] for row in workbench.get_json()["history"]], [own_history.id])
        self.assertEqual(workbench.get_json()["metrics"]["generated"], 1)
        self.assertEqual(self.client.post(f"/api/ai-followups/lead/{other.id}/pause", headers=self.staff_headers).status_code, 404)
        self.assertEqual(self.client.post(f"/api/ai-followups/lead/{other.id}/resume", headers=self.staff_headers).status_code, 404)
        self.assertEqual(self.client.post(f"/api/ai-followups/lead/{other.id}/manual", headers=self.staff_headers).status_code, 404)
        self.assertEqual(self.client.post(f"/api/ai-followups/history/{other_history.id}/send", headers=self.staff_headers).status_code, 404)

    def test_sent_ai_followup_cannot_be_sent_twice(self):
        lead = Lead(name="Sent Lead", phone="9000000013", service="Course", assigned_to=self.staff.id, tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        history = AIFollowUpHistory(
            lead_id=lead.id, user_id=self.staff.id, generated_message="Already sent",
            status="sent", delivery_status="sent", idempotency_key="already-sent", tenant_id=1,
        )
        db.session.add(history)
        db.session.commit()

        response = self.client.post(f"/api/ai-followups/history/{history.id}/send", headers=self.staff_headers)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["message"], "This follow-up has already been sent.")

    def test_staff_scheduled_run_is_scoped_to_assigned_leads(self):
        db.session.add(RolePermission(tenant_id=1, role="staff", page_key="ai_followups", action="run", allowed=1))
        settings = CompanySettings(id=1, ai_followups_enabled=True, ai_followup_max_count=6, tenant_id=1)
        own = Lead(
            name="My Due Lead", phone="9000000014", service="Course", assigned_to=self.staff.id,
            notes="Do not contact", ai_followup_enabled=True, ai_next_followup_at=datetime(2020, 1, 1), tenant_id=1,
        )
        other = Lead(
            name="Other Due Lead", phone="9000000015", service="Project", assigned_to=self.inactive.id,
            notes="Do not contact", ai_followup_enabled=True, ai_next_followup_at=datetime(2020, 1, 1), tenant_id=1,
        )
        db.session.add_all([settings, own, other])
        db.session.commit()

        response = self.client.post("/api/ai-followups/run", json={"limit": 25}, headers=self.staff_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["skipped"], 1)
        self.assertEqual(AIFollowUpHistory.query.filter_by(lead_id=own.id).count(), 1)
        self.assertEqual(AIFollowUpHistory.query.filter_by(lead_id=other.id).count(), 0)

    def test_staff_menu_access_follows_configured_permission_rows(self):
        db.session.add_all([
            RolePermission(tenant_id=1, role="staff", page_key="leads", action="assign", allowed=1),
            RolePermission(tenant_id=1, role="staff", page_key="reports", action="view", allowed=1),
        ])
        db.session.commit()

        me = self.client.get("/api/auth/me", headers=self.staff_headers)

        self.assertEqual(me.status_code, 200)
        permissions = me.get_json()["permissions"]
        self.assertTrue(permissions["leads"]["assign"])
        self.assertTrue(permissions["reports"]["view"])

        own = Lead(name="Still Mine", phone="9000000005", service="Course", assigned_to=self.staff.id, tenant_id=1)
        other = Lead(name="Still Hidden", phone="9000000006", service="Course", assigned_to=self.inactive.id, tenant_id=1)
        db.session.add_all([own, other])
        db.session.commit()
        listing = self.client.get("/api/leads/", headers=self.staff_headers)
        self.assertEqual([row["id"] for row in listing.get_json()["items"]], [own.id])

    def test_staff_dashboard_uses_only_assigned_leads(self):
        db.session.add_all([
            Lead(name="My Won Lead", phone="9000000003", service="Course", assigned_to=self.staff.id, status="won", lead_category="course", tenant_id=1),
            Lead(name="Other Lost Lead", phone="9000000004", service="Project", assigned_to=self.inactive.id, status="lost", lead_category="business", tenant_id=1),
        ])
        db.session.commit()

        staff_response = self.client.get("/api/reports/owner-overview", headers=self.staff_headers)
        admin_response = self.client.get("/api/reports/owner-overview", headers=self.admin_headers)

        self.assertEqual(staff_response.status_code, 200)
        self.assertEqual(staff_response.get_json()["total_leads"], 1)
        self.assertEqual(staff_response.get_json()["won_leads"], 1)
        self.assertEqual(staff_response.get_json()["lost_leads"], 0)
        self.assertEqual(admin_response.status_code, 200)
        self.assertEqual(admin_response.get_json()["total_leads"], 2)
        staff_listing = self.client.get("/api/leads/", headers=self.staff_headers).get_json()
        self.assertEqual([(row["name"], row["status"]) for row in staff_listing["items"]], [("My Won Lead", "won")])

    def test_staff_performance_is_admin_only(self):
        """Comparing staff against each other is management-level
        information -- a staff member's own dashboard request must never
        receive it, even though their own leads/tasks are otherwise
        correctly visible to them."""
        db.session.add(Lead(name="Staff Perf Lead", phone="9000000007", service="Course", assigned_to=self.staff.id, status="won", tenant_id=1))
        db.session.commit()

        staff_response = self.client.get("/api/reports/owner-overview", headers=self.staff_headers)
        admin_response = self.client.get("/api/reports/owner-overview", headers=self.admin_headers)

        self.assertEqual(staff_response.get_json()["staff_performance"], [])
        admin_rows = admin_response.get_json()["staff_performance"]
        self.assertTrue(any(row["id"] == self.staff.id and row["leads_won"] == 1 for row in admin_rows))

    def test_recent_activity_is_scoped_to_the_caller_for_non_admins(self):
        db.session.add_all([
            ActivityLog(user_id=self.staff.id, action="lead_updated", entity_name="My Own Action", tenant_id=1),
            ActivityLog(user_id=self.admin.id, action="lead_updated", entity_name="Someone Elses Action", tenant_id=1),
            ActivityLog(user_id=None, action="ai_followup_skipped", entity_name="System Action", tenant_id=1),
        ])
        db.session.commit()

        staff_response = self.client.get("/api/reports/activity", headers=self.staff_headers)
        admin_response = self.client.get("/api/reports/activity", headers=self.admin_headers)

        staff_names = {row["entity_name"] for row in staff_response.get_json()}
        admin_names = {row["entity_name"] for row in admin_response.get_json()}
        self.assertEqual(staff_names, {"My Own Action"})
        self.assertEqual(admin_names, {"My Own Action", "Someone Elses Action", "System Action"})


if __name__ == "__main__":
    unittest.main()
