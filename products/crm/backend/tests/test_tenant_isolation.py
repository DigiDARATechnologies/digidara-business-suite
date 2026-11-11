import hashlib
import hmac
import json
import os
import time
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-tenant-isolation-secret"
os.environ["JWT_SECRET_KEY"] = "test-tenant-isolation-jwt-secret"
# NOTE: CRM_INTEGRATION_API_KEY/SIGNING_SECRET are deliberately NOT set here.
# Config.* class attributes are baked in from os.environ the first time
# config.py is imported in this test process, so whichever test module
# Python imports first would "win" for every other test file that also sets
# these at module level -- see test_google_form_lead_integration.py /
# test_voice_ai_lead_integration.py / test_whatsapp_campaigns.py, which all
# correctly set these per-instance via self.app.config.update(...) in
# setUp() instead. This file does the same, in setUp() below.

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import (
    AIFollowUpHistory, Campaign, Course, Customer, Lead, Notification, SavedView, Task, Tenant,
    TenantSyncSource, User, WorkflowRule, WorkflowRuleRun,
)
from routes.ai_followups import build_context, process_due_followups, template_for


class TenantIsolationTestCase(unittest.TestCase):
    """Two tenants (A = legacy id 1, B = a second real tenant, id 2), each
    with their own admin and a full set of records. Every test asserts that
    tenant A's admin -- even though "admin" would previously have meant
    "unfiltered access to everything" in several places this phase fixed --
    can never see, guess into, or affect tenant B's rows, and vice versa."""

    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            CRM_INTEGRATION_API_KEY="test-integration-key",
            CRM_INTEGRATION_SIGNING_SECRET="test-integration-secret",
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()

        # These isolation tests exercise every paid feature, including
        # Premium-only AI chat, so the fixture must explicitly own Premium.
        db.session.add(Tenant(id=1, name="Tenant A", slug="tenant-a", status="active",
                              plan_code="premium", subscription_status="active"))
        db.session.add(Tenant(id=2, name="Tenant B", slug="tenant-b", status="active",
                              plan_code="premium", subscription_status="active"))
        db.session.flush()

        self.admin_a = User(name="Admin A", email="admin@a.example", role="admin", is_active=1, tenant_id=1)
        self.admin_a.set_password("Admin@1234")
        self.admin_b = User(name="Admin B", email="admin@b.example", role="admin", is_active=1, tenant_id=2)
        self.admin_b.set_password("Admin@1234")
        db.session.add_all([self.admin_a, self.admin_b])
        db.session.commit()

        self.lead_a = Lead(name="A Lead", phone="9000000001", service="Course", status="new", tenant_id=1, assigned_to=self.admin_a.id)
        self.lead_b = Lead(name="B Lead", phone="9000000002", service="Course", status="new", tenant_id=2, assigned_to=self.admin_b.id)
        db.session.add_all([self.lead_a, self.lead_b])
        db.session.commit()

        self.customer_a = Customer(lead_id=self.lead_a.id, name="A Customer", phone="9000000001", service="Course", tenant_id=1, assigned_to=self.admin_a.id)
        self.customer_b = Customer(lead_id=self.lead_b.id, name="B Customer", phone="9000000002", service="Course", tenant_id=2, assigned_to=self.admin_b.id)
        db.session.add_all([self.customer_a, self.customer_b])

        self.task_a = Task(title="A Task", status="pending", tenant_id=1, assigned_to=self.admin_a.id, created_by=self.admin_a.id)
        self.task_b = Task(title="B Task", status="pending", tenant_id=2, assigned_to=self.admin_b.id, created_by=self.admin_b.id)
        db.session.add_all([self.task_a, self.task_b])

        self.campaign_a = Campaign(name="A Campaign", channel="WhatsApp", message_body="hi", status="draft", tenant_id=1, created_by=self.admin_a.id)
        self.campaign_b = Campaign(name="B Campaign", channel="WhatsApp", message_body="hi", status="draft", tenant_id=2, created_by=self.admin_b.id)
        db.session.add_all([self.campaign_a, self.campaign_b])

        self.rule_a = WorkflowRule(
            name="A Rule", entity_type="lead", trigger_type="status_changed",
            trigger_config=json.dumps({"to_status": "any"}), conditions="{}",
            actions=json.dumps([{"type": "create_notification", "target": "assignee", "title": "A fired"}]),
            is_active=1, tenant_id=1, created_by=self.admin_a.id,
        )
        self.rule_b = WorkflowRule(
            name="B Rule", entity_type="lead", trigger_type="status_changed",
            trigger_config=json.dumps({"to_status": "any"}), conditions="{}",
            actions=json.dumps([{"type": "create_notification", "target": "assignee", "title": "B fired"}]),
            is_active=1, tenant_id=2, created_by=self.admin_b.id,
        )
        db.session.add_all([self.rule_a, self.rule_b])

        self.notification_a = Notification(user_id=self.admin_a.id, type="task_assigned", title="A note", tenant_id=1)
        self.notification_b = Notification(user_id=self.admin_b.id, type="task_assigned", title="B note", tenant_id=2)
        db.session.add_all([self.notification_a, self.notification_b])

        self.saved_view_a = SavedView(user_id=self.admin_a.id, module="leads", name="A view", filters="{}", tenant_id=1)
        self.saved_view_b = SavedView(user_id=self.admin_b.id, module="leads", name="B view", filters="{}", tenant_id=2)
        db.session.add_all([self.saved_view_a, self.saved_view_b])

        self.course_a = Course(name="A Course", tenant_id=1)
        self.course_b = Course(name="B Course", tenant_id=2)
        db.session.add_all([self.course_a, self.course_b])
        db.session.commit()

        self.client = self.app.test_client()
        self.headers_a = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin_a.id))}"}
        self.headers_b = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin_b.id))}"}

        # Per-tenant company settings with distinct "secrets" -- the exact
        # thing that leaking across tenants would be worst: another
        # tenant's WhatsApp/Gmail credentials.
        self._set_company_settings(
            1, whatsapp_api_token="tenant-a-whatsapp-secret", whatsapp_phone_number_id="a-phone-id",
            gmail_app_password="tenant-a-gmail-secret", gmail_address="a@tenant-a.example",
        )
        self._set_company_settings(
            2, whatsapp_api_token="tenant-b-whatsapp-secret", whatsapp_phone_number_id="b-phone-id",
            gmail_app_password="tenant-b-gmail-secret", gmail_address="b@tenant-b.example",
        )

    def _set_company_settings(self, tenant_id, **fields):
        headers = self.headers_a if tenant_id == 1 else self.headers_b
        # Touch /company first so row() creates this tenant's settings row.
        self.client.get("/api/settings/company", headers=headers)
        from models import CompanySettings
        row = CompanySettings.query.filter_by(tenant_id=tenant_id).first()
        for key, value in fields.items():
            setattr(row, key, value)
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    # --- list endpoints never include the other tenant's rows ---------------

    def test_leads_list_is_tenant_scoped(self):
        names = {row["name"] for row in self.client.get("/api/leads/", headers=self.headers_a).get_json()["items"]}
        self.assertIn("A Lead", names)
        self.assertNotIn("B Lead", names)

    def test_customers_list_is_tenant_scoped(self):
        names = {row["name"] for row in self.client.get("/api/customers/", headers=self.headers_a).get_json()["items"]}
        self.assertIn("A Customer", names)
        self.assertNotIn("B Customer", names)

    def test_tasks_list_is_tenant_scoped(self):
        titles = {row["title"] for row in self.client.get("/api/tasks/", headers=self.headers_a).get_json()}
        self.assertIn("A Task", titles)
        self.assertNotIn("B Task", titles)

    def test_campaigns_list_is_tenant_scoped(self):
        names = {row["name"] for row in self.client.get("/api/campaigns/", headers=self.headers_a).get_json()}
        self.assertIn("A Campaign", names)
        self.assertNotIn("B Campaign", names)

    def test_employees_list_is_tenant_scoped(self):
        names = {row["name"] for row in self.client.get("/api/employees/", headers=self.headers_a).get_json()}
        self.assertIn("Admin A", names)
        self.assertNotIn("Admin B", names)

    def test_workflows_list_is_tenant_scoped(self):
        names = {row["name"] for row in self.client.get("/api/workflows/", headers=self.headers_a).get_json()}
        self.assertIn("A Rule", names)
        self.assertNotIn("B Rule", names)

    def test_notifications_list_is_tenant_scoped(self):
        titles = {row["title"] for row in self.client.get("/api/notifications/", headers=self.headers_a).get_json()}
        self.assertIn("A note", titles)
        self.assertNotIn("B note", titles)

    def test_saved_views_list_is_tenant_scoped(self):
        names = {row["name"] for row in self.client.get("/api/saved-views/", headers=self.headers_a).get_json()}
        self.assertIn("A view", names)
        self.assertNotIn("B view", names)

    def test_saved_view_names_are_unique_for_the_user_and_module(self):
        response = self.client.post("/api/saved-views/", headers=self.headers_a, json={
            "module": "leads", "name": "  a VIEW  ", "filters": {"tag": "hot"},
        })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["message"], "A saved view with this name already exists")
        self.assertEqual(SavedView.query.filter_by(tenant_id=1, user_id=self.admin_a.id, module="leads").count(), 1)

    def test_saved_view_can_be_deleted_only_by_its_owner(self):
        blocked = self.client.delete(f"/api/saved-views/{self.saved_view_b.id}", headers=self.headers_a)
        self.assertEqual(blocked.status_code, 404)
        deleted = self.client.delete(f"/api/saved-views/{self.saved_view_a.id}", headers=self.headers_a)
        self.assertEqual(deleted.status_code, 200)
        self.assertIsNone(db.session.get(SavedView, self.saved_view_a.id))
        self.assertIsNotNone(db.session.get(SavedView, self.saved_view_b.id))

    def test_global_search_covers_features_and_tenant_records(self):
        feature_items = self.client.get("/api/search/?q=settings", headers=self.headers_a).get_json()["items"]
        self.assertTrue(any(item["module"] == "Feature" and item["href"] == "/settings" for item in feature_items))

        campaign_items = self.client.get("/api/search/?q=A%20Campaign", headers=self.headers_a).get_json()["items"]
        self.assertTrue(any(item["module"] == "Campaigns" and item["title"] == "A Campaign" for item in campaign_items))

        hidden_items = self.client.get("/api/search/?q=B%20Campaign", headers=self.headers_a).get_json()["items"]
        self.assertFalse(any(item["module"] == "Campaigns" and item["title"] == "B Campaign" for item in hidden_items))

        workflow_items = self.client.get("/api/search/?q=A%20Rule", headers=self.headers_a).get_json()["items"]
        self.assertTrue(any(item["module"] == "Workflows" and item["title"] == "A Rule" for item in workflow_items))

        employee_items = self.client.get("/api/search/?q=Admin", headers=self.headers_a).get_json()["items"]
        employee_names = {item["title"] for item in employee_items if item["module"] == "Employees"}
        self.assertIn("Admin A", employee_names)
        self.assertNotIn("Admin B", employee_names)

        lead_items = self.client.get("/api/search/?q=A%20Lead", headers=self.headers_a).get_json()["items"]
        lead = next(item for item in lead_items if item["module"] == "Leads" and item["title"] == "A Lead")
        self.assertEqual(lead["href"], "/leads?search=A+Lead")

    # NOTE: routes/education.py (Course/Batch/Student) is not covered here --
    # its blueprint is never registered in app.py, so every /api/education/*
    # route is currently unreachable (404) regardless of tenant. Pre-existing,
    # unrelated to tenant isolation -- flagged separately, not fixed here.

    # --- guessing another tenant's numeric id 404s, never 403 or 200 --------

    def test_lead_detail_cross_tenant_id_is_404(self):
        response = self.client.get(f"/api/leads/{self.lead_b.id}", headers=self.headers_a)
        self.assertEqual(response.status_code, 404)

    def test_lead_update_cross_tenant_id_is_404(self):
        response = self.client.put(f"/api/leads/{self.lead_b.id}", json={"name": "Hijacked"}, headers=self.headers_a)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(db.session.get(Lead, self.lead_b.id).name, "B Lead")

    def test_lead_delete_cross_tenant_id_is_404(self):
        response = self.client.delete(f"/api/leads/{self.lead_b.id}", headers=self.headers_a)
        self.assertEqual(response.status_code, 404)
        self.assertIsNotNone(db.session.get(Lead, self.lead_b.id))

    def test_customer_detail_cross_tenant_id_is_404(self):
        response = self.client.get(f"/api/customers/{self.customer_b.id}", headers=self.headers_a)
        self.assertEqual(response.status_code, 404)

    def test_customer_update_cross_tenant_id_is_404(self):
        response = self.client.put(f"/api/customers/{self.customer_b.id}", json={"name": "Hijacked"}, headers=self.headers_a)
        self.assertEqual(response.status_code, 404)

    def test_task_detail_cross_tenant_id_is_404(self):
        response = self.client.get(f"/api/tasks/{self.task_b.id}/send-reminder", headers=self.headers_a)
        # send-reminder is POST-only; hit update instead for a clean GET-shaped check.
        response = self.client.put(f"/api/tasks/{self.task_b.id}", json={"title": "Hijacked"}, headers=self.headers_a)
        self.assertEqual(response.status_code, 404)

    def test_task_delete_cross_tenant_id_is_404(self):
        response = self.client.delete(f"/api/tasks/{self.task_b.id}", headers=self.headers_a)
        self.assertEqual(response.status_code, 404)
        self.assertIsNotNone(db.session.get(Task, self.task_b.id))

    def test_campaign_detail_cross_tenant_id_is_404(self):
        response = self.client.get(f"/api/campaigns/{self.campaign_b.id}", headers=self.headers_a)
        self.assertEqual(response.status_code, 404)

    def test_workflow_update_cross_tenant_id_is_404(self):
        response = self.client.put(f"/api/workflows/{self.rule_b.id}", json={"name": "Hijacked"}, headers=self.headers_a)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(db.session.get(WorkflowRule, self.rule_b.id).name, "B Rule")

    def test_employee_update_cross_tenant_id_is_404(self):
        response = self.client.put(f"/api/employees/{self.admin_b.id}", json={"name": "Hijacked"}, headers=self.headers_a)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(db.session.get(User, self.admin_b.id).name, "Admin B")

    # --- company_settings: another tenant's credentials must never appear ---

    def test_company_settings_credentials_are_tenant_isolated(self):
        integrations_a = self.client.get("/api/settings/integrations", headers=self.headers_a).get_json()
        integrations_b = self.client.get("/api/settings/integrations", headers=self.headers_b).get_json()

        # Each tenant sees its own configured-secret flag...
        self.assertTrue(integrations_a["whatsapp"]["configured"])
        self.assertTrue(integrations_b["whatsapp"]["configured"])
        # ...and the raw response never contains the OTHER tenant's secret text.
        raw_a = json.dumps(integrations_a)
        raw_b = json.dumps(integrations_b)
        self.assertNotIn("tenant-b-whatsapp-secret", raw_a)
        self.assertNotIn("tenant-b-gmail-secret", raw_a)
        self.assertNotIn("tenant-a-whatsapp-secret", raw_b)
        self.assertNotIn("tenant-a-gmail-secret", raw_b)

    def test_company_settings_update_never_touches_other_tenant_row(self):
        self.client.put("/api/settings/company", json={"company_name": "A Renamed"}, headers=self.headers_a)
        from models import CompanySettings
        self.assertEqual(CompanySettings.query.filter_by(tenant_id=1).first().company_name, "A Renamed")
        self.assertNotEqual(CompanySettings.query.filter_by(tenant_id=2).first().company_name, "A Renamed")

    # --- workflow rule execution: a status change must only fire that ------
    # --- tenant's own rules (real bug fixed in services/workflow_service.py)

    def test_lead_status_change_only_fires_the_owning_tenants_workflow_rules(self):
        response = self.client.put(f"/api/leads/{self.lead_a.id}", json={"status": "contacted"}, headers=self.headers_a)
        self.assertEqual(response.status_code, 200)

        runs_for_a = WorkflowRuleRun.query.filter_by(rule_id=self.rule_a.id).all()
        runs_for_b = WorkflowRuleRun.query.filter_by(rule_id=self.rule_b.id).all()
        self.assertEqual(len(runs_for_a), 1)
        self.assertEqual(len(runs_for_b), 0)

        titles = {row.title for row in Notification.query.filter_by(user_id=self.admin_a.id).all()}
        self.assertIn("A fired", titles)
        self.assertNotIn("B fired", titles)

    # --- AI chat's scoped_query() must not return cross-tenant rows --------
    # --- (real bug: admins got a fully unfiltered query before this phase) -

    def test_ai_chat_leads_tool_is_tenant_scoped_even_for_admin(self):
        with patch("routes.ai_copilot.llm_json") as llm_json:
            llm_json.side_effect = [
                {"tool": "leads", "query": "how many leads do we have", "owner_requested": False, "owner_id": None},
                {"answer": "", "insights": [], "actions": []},
            ]
            response = self.client.post("/api/ai-chat/ask", json={"prompt": "how many leads do we have"}, headers=self.headers_a)
        self.assertEqual(response.status_code, 200)
        metrics = response.get_json()["structured"]["metrics"]
        matching = next(item["value"] for item in metrics if item["label"] == "Matching leads")
        self.assertEqual(matching, 1)  # only tenant A's one lead, never tenant B's

    def test_ai_chat_customers_tool_is_tenant_scoped_even_for_admin(self):
        with patch("routes.ai_copilot.llm_json") as llm_json:
            llm_json.side_effect = [
                {"tool": "customers", "query": "how many customers", "owner_requested": False, "owner_id": None},
                {"answer": "", "insights": [], "actions": []},
            ]
            response = self.client.post("/api/ai-chat/ask", json={"prompt": "how many customers"}, headers=self.headers_a)
        self.assertEqual(response.status_code, 200)
        metrics = response.get_json()["structured"]["metrics"]
        matching = next(item["value"] for item in metrics if item["label"] == "Matching customers")
        self.assertEqual(matching, 1)

    # --- WhatsApp and AI follow-up data must never cross workspaces --------

    @patch("routes.communication.bot_db_connection")
    @patch("routes.communication.bot_rows")
    def test_legacy_whatsapp_database_is_blocked_for_non_owner_tenant(self, bot_rows, bot_connection):
        self.app.config["WHATSAPP_BOT_CRM_TENANT_ID"] = 1
        responses = [
            self.client.post("/api/communication/sync-whatsapp-leads", headers=self.headers_b),
            self.client.get("/api/communication/whatsapp-sessions", headers=self.headers_b),
            self.client.get("/api/communication/whatsapp-history/919999999999", headers=self.headers_b),
        ]
        self.assertTrue(all(response.status_code == 403 for response in responses))
        bot_rows.assert_not_called()
        bot_connection.assert_not_called()

    def test_ai_followup_context_and_history_are_tenant_scoped(self):
        cross_tenant_task = Task(
            title="Tenant B confidential task", status="pending", related_type="lead",
            related_name=self.lead_a.name, tenant_id=2, assigned_to=self.admin_b.id,
            created_by=self.admin_b.id,
        )
        own_history = AIFollowUpHistory(
            lead_id=self.lead_a.id, status="sent", generated_message="Tenant A message",
            idempotency_key="tenant-a-history", tenant_id=1,
        )
        cross_history = AIFollowUpHistory(
            lead_id=self.lead_a.id, status="sent", generated_message="Tenant B confidential message",
            idempotency_key="tenant-b-history", tenant_id=2,
        )
        db.session.add_all([cross_tenant_task, own_history, cross_history])
        db.session.commit()

        context = build_context(self.lead_a)
        self.assertNotIn("Tenant B confidential", context)
        response = self.client.get(f"/api/ai-followups/lead/{self.lead_a.id}", headers=self.headers_a)
        self.assertEqual(response.status_code, 200)
        messages = [row.get("generated_message") for row in response.get_json()["history"]]
        self.assertIn("Tenant A message", messages)
        self.assertNotIn("Tenant B confidential message", messages)

    # --- Phase 3: inbound sync tenant mapping + dedup -----------------------

    def test_followup_scheduler_admin_run_cannot_process_other_tenant(self):
        from models import CompanySettings
        for lead in (self.lead_a, self.lead_b):
            lead.ai_followup_enabled = True
            lead.ai_next_followup_at = datetime.utcnow() - timedelta(minutes=1)
        for settings in CompanySettings.query.all():
            settings.ai_followups_enabled = False
        self.app.config["AI_FOLLOWUP_TEST_MODE"] = False
        db.session.commit()
        process_due_followups(actor_id=self.admin_a.id)
        db.session.commit()
        self.assertFalse(self.lead_a.ai_followup_enabled)
        self.assertTrue(self.lead_b.ai_followup_enabled)
        self.assertEqual(AIFollowUpHistory.query.filter_by(tenant_id=2).count(), 0)

    def test_followup_templates_and_provider_credentials_use_explicit_tenant(self):
        from models import AIFollowUpTemplate
        from services.email_service import email_credentials
        from services.whatsapp_service import whatsapp_credentials
        self.lead_b.tag = "hot"
        db.session.add_all([
            AIFollowUpTemplate(tenant_id=1, temperature="hot", sequence_step=1, template_body="A private template"),
            AIFollowUpTemplate(tenant_id=2, temperature="hot", sequence_step=1, template_body="B private template"),
        ])
        db.session.commit()
        self.app.config.update(WHATSAPP_ACCESS_TOKEN="global-secret", WHATSAPP_PHONE_NUMBER_ID="global-phone", SMTP_USER="global@example.com", SMTP_PASS="global-secret")
        self.assertEqual(template_for(self.lead_b, 1).template_body, "B private template")
        token, phone, _ = whatsapp_credentials(2)
        self.assertEqual((token, phone), ("tenant-b-whatsapp-secret", "b-phone-id"))
        self.assertEqual(email_credentials(2)[1:3], ("b@tenant-b.example", "tenant-b-gmail-secret"))
        self._set_company_settings(2, whatsapp_api_token="", whatsapp_phone_number_id="", gmail_address="", gmail_app_password="")
        self.assertFalse(whatsapp_credentials(2)[0])
        self.assertFalse(whatsapp_credentials(2)[1])
        self.assertEqual(email_credentials(2)[1:3], ("", ""))

    def test_unconfigured_gmail_status_does_not_expose_other_tenant_or_global_sender(self):
        from models import Integration
        from services.email_service import send_email
        self._set_company_settings(2, gmail_address="", gmail_app_password="")
        db.session.add(Integration(name="Gmail", type="email", is_active=True, tenant_id=1,
                                  config={"from_email": "private@a.example", "app_password": "private-secret"}))
        self.app.config.update(SMTP_USER="global@example.com", SMTP_PASS="global-secret")
        db.session.commit()
        response = self.client.get("/api/settings/integrations", headers=self.headers_b)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["gmail"], {"configured": False, "address": "", "secret_configured": False})
        with patch("services.email_service.smtplib.SMTP") as smtp:
            result = send_email("customer@example.com", "Subject", "Body", tenant_id=2)
        self.assertTrue(result["skipped"])
        smtp.assert_not_called()

    def test_chatbot_conversations_and_actions_cannot_be_accessed_across_tenants(self):
        from models import AIActionLog, AIInteraction
        chat = AIInteraction(tenant_id=2, user_id=self.admin_b.id, conversation_id="private-b-chat", prompt="secret", response="private response")
        action = AIActionLog(tenant_id=2, requested_by=self.admin_b.id, tool="lead_delete", target_type="lead", target_id=self.lead_b.id, payload="{}")
        db.session.add_all([chat, action])
        db.session.commit()
        self.assertEqual(self.client.patch("/api/ai-chat/conversations/private-b-chat", json={"title": "stolen"}, headers=self.headers_a).status_code, 404)
        self.assertEqual(self.client.delete("/api/ai-chat/conversations/private-b-chat", headers=self.headers_a).status_code, 404)
        self.assertEqual(self.client.get(f"/api/ai-chat/actions/{action.id}", headers=self.headers_a).status_code, 404)
        self.assertEqual(self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.headers_a).status_code, 404)
        self.assertEqual(action.status, "proposed")
        self.assertIsNotNone(db.session.get(Lead, self.lead_b.id))

    @patch("routes.integrations.requests.post")
    def test_outbound_sync_without_tenant_mapping_never_calls_shared_source(self, sender):
        self.app.config.update(VOICE_AI_SYNC_URL="https://example.invalid/sync", VOICE_AI_SYNC_API_KEY="shared", VOICE_AI_SYNC_TENANT_ID="another-workspace")
        self.assertEqual(self.client.post("/api/integrations/sync/voice-ai", headers=self.headers_b).status_code, 409)  # not connected
        sender.assert_not_called()

    def _post_synced_lead(self, phone, source_tenant_id, source_system="voice_ai"):
        body = json.dumps({
            "source_system": source_system, "phone": phone, "name": "Synced Caller",
            "tenant_id": source_tenant_id,
        }).encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(
            b"test-integration-secret", f"{timestamp}.".encode() + body, hashlib.sha256,
        ).hexdigest()
        return self.client.post(
            "/api/integrations/leads", data=body, content_type="application/json",
            headers={"X-CRM-API-Key": "test-integration-key", "X-CRM-Timestamp": timestamp, "X-CRM-Signature": signature},
        )

    def test_mapped_source_tenant_routes_the_synced_lead_to_the_correct_crm_tenant(self):
        db.session.add(TenantSyncSource(crm_tenant_id=2, source_system="voice_ai", source_tenant_id="voice-tenant-99"))
        db.session.commit()

        response = self._post_synced_lead("9000009999", "voice-tenant-99")
        self.assertEqual(response.status_code, 201)
        lead = Lead.query.filter_by(phone="9000009999").first()
        self.assertEqual(lead.tenant_id, 2)

    def test_unmapped_source_tenant_is_rejected_instead_of_leaking_to_a_default_tenant(self):
        response = self._post_synced_lead("9000008888", "some-unmapped-voice-tenant")
        # Non-2xx so Voice AI keeps the event queued instead of marking it delivered.
        self.assertEqual(response.status_code, 409)
        lead = Lead.query.filter_by(phone="9000008888").first()
        self.assertIsNone(lead)
        self.assertIn("not mapped", response.get_json()["skipped"][0]["reason"])

    def test_dedup_does_not_merge_two_tenants_leads_with_the_same_phone(self):
        db.session.add_all([
            TenantSyncSource(crm_tenant_id=2, source_system="voice_ai", source_tenant_id="voice-tenant-99"),
            TenantSyncSource(crm_tenant_id=1, source_system="voice_ai", source_tenant_id="voice-tenant-1"),
        ])
        db.session.commit()

        same_phone = "9000007777"
        self._post_synced_lead(same_phone, "voice-tenant-99")  # -> tenant 2
        self._post_synced_lead(same_phone, "voice-tenant-1")  # explicitly mapped -> tenant 1

        leads = Lead.query.filter_by(phone=same_phone).all()
        self.assertEqual(len(leads), 2)
        self.assertEqual({lead.tenant_id for lead in leads}, {1, 2})

    def test_outbound_sync_uses_mapped_tenant_when_configured(self):
        db.session.add(TenantSyncSource(crm_tenant_id=1, source_system="voice_ai", source_tenant_id="mapped-outbound-tenant"))
        db.session.commit()
        self.app.config["VOICE_AI_SYNC_URL"] = "http://voice-ai.invalid/integrations/crm/sync"
        self.app.config["VOICE_AI_SYNC_API_KEY"] = "shared-key"
        self.app.config["VOICE_AI_SYNC_TENANT_ID"] = "fallback-tenant-should-not-be-used"

        with patch("routes.integrations.requests.post") as mock_post:
            mock_post.return_value.raise_for_status.return_value = None
            mock_post.return_value.json.return_value = {"ok": True}
            self.client.post("/api/integrations/sync/voice-ai", headers=self.headers_a)

        sent_tenant_id = mock_post.call_args.kwargs["json"]["tenant_id"]
        self.assertEqual(sent_tenant_id, "mapped-outbound-tenant")

    def test_customer_cannot_link_to_foreign_user_or_lead(self):
        headers = self.headers_a
        if callable(headers):
            headers = headers()
        for changes in ({"assigned_to": self.admin_b.id}, {"lead_id": self.lead_b.id}):
            response = self.client.put(f"/api/customers/{self.customer_a.id}", headers=headers, json={**changes, "custom_fields": {}})
            self.assertEqual(response.status_code, 400)
        db.session.expire_all()
        self.assertEqual(self.customer_a.lead_id, self.lead_a.id)
        self.assertEqual(self.customer_a.assigned_to, self.admin_a.id)

    def test_customer_corrupt_assignee_does_not_disclose_name(self):
        self.customer_a.assigned_to = self.admin_b.id
        db.session.commit()
        response = self.client.get(f"/api/customers/{self.customer_a.id}", headers=self.headers_a)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.get_json()["assigned_name"])

    def test_customer_corrupt_lead_does_not_disclose_interest(self):
        extra = Lead(tenant_id=2, name="Private", phone="9000000099", service="SECRET TENANT B INTEREST", assigned_to=self.admin_b.id)
        db.session.add(extra)
        db.session.flush()
        self.customer_a.lead_id = extra.id
        db.session.commit()
        response = self.client.get("/api/customers/", headers=self.headers_a)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("SECRET TENANT B INTEREST", response.get_data(as_text=True))

    def test_customer_can_keep_own_references_and_be_unassigned(self):
        response = self.client.put(f"/api/customers/{self.customer_a.id}", headers=self.headers_a, json={"lead_id": self.lead_a.id, "assigned_to": None, "custom_fields": {}})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.get_json()["assigned_to"])


if __name__ == "__main__":
    unittest.main()
