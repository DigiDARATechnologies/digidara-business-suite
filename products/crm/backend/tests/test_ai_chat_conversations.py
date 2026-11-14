import os
import sys
import types
import unittest
from datetime import date, datetime
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-ai-chat-secret"
os.environ["JWT_SECRET_KEY"] = "test-ai-chat-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import AIInteraction, Campaign, Customer, Lead, RolePermission, Task, Tenant, User, WorkflowRule
from routes.ai_copilot import llm_json as real_llm_json, parse_llm_json


class AIChatConversationTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, OPENAI_API_KEY="")
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(
            id=1, name="Test Tenant", slug="test-tenant", status="active",
            plan_code="premium", subscription_status="active",
        ))
        db.session.flush()
        user = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        user.set_password("Admin@1234")
        db.session.add(user)
        db.session.commit()
        self.user_id = user.id
        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
        self.client = self.app.test_client()
        self.llm_patch = patch("routes.ai_copilot.llm_json", side_effect=self.fake_llm_json)
        self.llm_patch.start()

    @staticmethod
    def fake_llm_json(system_prompt, payload):
        if "planning component" not in system_prompt:
            return None
        question = payload["question"].lower()
        if "employee" in question or "staff" in question:
            tool = "employees"
        elif "campaign" in question:
            tool = "campaigns"
        elif "workflow" in question:
            tool = "workflows"
        else:
            tool = "leads"
        return {"tool": tool, "query": payload["question"], "owner_requested": False, "owner_id": None}

    def tearDown(self):
        self.llm_patch.stop()
        db.session.remove()
        db.drop_all()
        self.context.pop()

    @patch("routes.ai_copilot.planned_database_answer")
    def test_questions_are_grouped_into_a_persistent_conversation(self, planned_answer):
        planned_answer.return_value = ({
            "answer": "There are 12 leads.",
            "intent": "database_query",
            "sources": "leads",
            "format": "summary",
            "structured": {"title": "Lead count", "points": ["Total leads: 12"]},
            "row_count": 12,
        }, "test-model")
        first = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "How many leads are there?"},
            headers=self.headers,
        )
        self.assertEqual(first.status_code, 200)
        conversation_id = first.get_json()["conversation_id"]

        second = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Show me the same lead count", "conversation_id": conversation_id},
            headers=self.headers,
        )
        self.assertEqual(second.status_code, 200)

        conversations = self.client.get("/api/ai-chat/conversations", headers=self.headers)
        self.assertEqual(conversations.status_code, 200)
        self.assertEqual(len(conversations.get_json()), 1)
        self.assertEqual(conversations.get_json()[0]["message_count"], 2)

        history = self.client.get(
            "/api/ai-chat/history",
            query_string={"conversation_id": conversation_id},
            headers=self.headers,
        )
        self.assertEqual(history.status_code, 200)
        self.assertEqual([item["prompt"] for item in history.get_json()], [
            "How many leads are there?",
            "Show me the same lead count",
        ])
        self.assertEqual(AIInteraction.query.filter_by(user_id=self.user_id).count(), 2)

    @patch("routes.ai_copilot.planned_database_answer")
    def test_user_can_rename_and_delete_only_their_conversation(self, planned_answer):
        planned_answer.return_value = ({
            "answer": "Grounded answer.", "intent": "database_query", "sources": "leads",
            "format": "summary", "structured": {"title": "Leads", "points": []}, "row_count": 1,
        }, "test-model")
        first = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show my leads"}, headers=self.headers,
        ).get_json()
        conversation_id = first["conversation_id"]
        self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Show them again", "conversation_id": conversation_id},
            headers=self.headers,
        )

        renamed = self.client.patch(
            f"/api/ai-chat/conversations/{conversation_id}",
            json={"title": "  Important   leads  "}, headers=self.headers,
        )
        self.assertEqual(renamed.status_code, 200)
        self.assertEqual(renamed.get_json()["title"], "Important leads")
        self.assertEqual(
            {row.conversation_title for row in AIInteraction.query.filter_by(conversation_id=conversation_id).all()},
            {"Important leads"},
        )

        pinned = self.client.patch(
            f"/api/ai-chat/conversations/{conversation_id}/pin",
            json={"is_pinned": True}, headers=self.headers,
        )
        self.assertEqual(pinned.status_code, 200)
        self.assertTrue(pinned.get_json()["is_pinned"])
        self.assertEqual(
            {row.is_pinned for row in AIInteraction.query.filter_by(conversation_id=conversation_id).all()},
            {True},
        )
        self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "One more follow-up", "conversation_id": conversation_id},
            headers=self.headers,
        )
        self.client.post(
            "/api/ai-chat/ask", json={"prompt": "A newer unpinned chat"}, headers=self.headers,
        )
        listed = self.client.get("/api/ai-chat/conversations", headers=self.headers).get_json()
        self.assertEqual(listed[0]["id"], conversation_id)
        self.assertTrue(listed[0]["is_pinned"])
        self.assertEqual(
            {row.is_pinned for row in AIInteraction.query.filter_by(conversation_id=conversation_id).all()},
            {True},
        )

        other = User(name="Other", email="other@example.com", role="admin", is_active=1, tenant_id=1)
        other.set_password("Admin@1234")
        db.session.add(other)
        db.session.commit()
        other_headers = {"Authorization": f"Bearer {create_access_token(identity=str(other.id))}"}
        self.assertEqual(self.client.patch(
            f"/api/ai-chat/conversations/{conversation_id}/pin",
            json={"is_pinned": False}, headers=other_headers,
        ).status_code, 404)
        self.assertEqual(self.client.delete(
            f"/api/ai-chat/conversations/{conversation_id}", headers=other_headers,
        ).status_code, 404)

        deleted = self.client.delete(
            f"/api/ai-chat/conversations/{conversation_id}", headers=self.headers,
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(AIInteraction.query.filter_by(conversation_id=conversation_id).count(), 0)

    @patch("routes.ai_copilot.planned_database_answer")
    def test_history_storage_is_pruned_to_configured_limits(self, planned_answer):
        planned_answer.return_value = ({
            "answer": "Grounded answer.",
            "intent": "database_query",
            "sources": "leads",
            "format": "summary",
            "structured": {"title": "CRM answer", "points": ["Current data checked"]},
            "row_count": 1,
        }, "test-model")
        self.app.config.update(AI_CHAT_MAX_CONVERSATIONS=2, AI_CHAT_MAX_MESSAGES_PER_CONVERSATION=2)

        first = self.client.post("/api/ai-chat/ask", json={"prompt": "Question one"}, headers=self.headers).get_json()
        conversation_id = first["conversation_id"]
        self.client.post("/api/ai-chat/ask", json={"prompt": "Question two", "conversation_id": conversation_id}, headers=self.headers)
        self.client.post("/api/ai-chat/ask", json={"prompt": "Question three", "conversation_id": conversation_id}, headers=self.headers)

        retained = self.client.get(
            "/api/ai-chat/history", query_string={"conversation_id": conversation_id}, headers=self.headers,
        ).get_json()
        self.assertEqual([row["prompt"] for row in retained], ["Question two", "Question three"])

        self.client.post("/api/ai-chat/ask", json={"prompt": "Second conversation"}, headers=self.headers)
        self.client.post("/api/ai-chat/ask", json={"prompt": "Third conversation"}, headers=self.headers)
        conversations = self.client.get("/api/ai-chat/conversations", headers=self.headers).get_json()
        self.assertEqual(len(conversations), 2)
        self.assertNotIn(conversation_id, [row["id"] for row in conversations])

    @patch("routes.ai_copilot.planned_database_answer")
    def test_follow_up_question_uses_recent_conversation_context(self, planned_answer):
        planned_answer.return_value = ({
            "answer": "Grounded answer.", "intent": "database_query", "sources": "leads",
            "format": "summary", "structured": {"title": "Leads", "points": []}, "row_count": 1,
        }, "test-model")
        first = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Which leads need attention?"}, headers=self.headers,
        ).get_json()
        self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Show those in a table", "conversation_id": first["conversation_id"]},
            headers=self.headers,
        )

        question, context = planned_answer.call_args_list[-1].args
        self.assertEqual(question, "Show those in a table")
        self.assertIn("Which leads need attention?", context[-1]["question"])

    def test_chat_answer_is_calculated_from_current_database_rows(self):
        db.session.add_all([
            Lead(name="Current Lead A", phone="9000000010", service="Course", status="new", tenant_id=1),
            Lead(name="Current Lead B", phone="9000000011", service="Project", status="won", tenant_id=1),
        ])
        db.session.commit()

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "How many leads are in the CRM?"}, headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["structured"]["metrics"][0]["value"], 2)
        self.assertEqual(body["sources"], "leads")

    @patch("routes.ai_copilot.crm_today", return_value=date(2026, 11, 14))
    def test_chat_returns_month_wise_crm_lead_data(self, _today):
        db.session.add_all([
            Lead(name="September Lead", phone="9000000001", service="Course", status="new", tenant_id=1,
                 created_at=datetime(2026, 9, 8, 10, 30)),
            Lead(name="October Win", phone="9000000002", service="Project", status="won", tenant_id=1,
                 created_at=datetime(2026, 10, 12, 11, 30)),
        ])
        db.session.commit()

        response = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Show monthly-wise CRM lead data"},
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["structured"]["title"], "Monthly CRM lead data")
        rows = {row["month"]: row for row in body["structured"]["table"]["rows"]}
        self.assertEqual(rows["Sep 2026"]["leads"], 1)
        self.assertEqual(rows["Oct 2026"]["won"], 1)
        self.assertEqual(rows["Nov 2026"]["leads"], 0)

    def test_chat_returns_requested_lead_name_and_phone_fields(self):
        db.session.add(Lead(name="Raji", phone="7358237370", service="Python Full Stack", status="new", tenant_id=1))
        db.session.commit()

        name_and_phone = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "I need the phone number of today's lead and name also"},
            headers=self.headers,
        ).get_json()
        name_only = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "I need the name of the lead today"},
            headers=self.headers,
        ).get_json()

        self.assertIn("Raji", name_and_phone["response"])
        self.assertIn("7358237370", name_and_phone["response"])
        self.assertIn("Raji", name_only["response"])
        self.assertNotIn("7358237370", name_only["response"])

    def test_chat_lists_lead_ids_when_user_asks_where_to_find_them(self):
        lead = Lead(name="Raji", phone="7358237370", service="Python Full Stack", status="new", tenant_id=1)
        db.session.add(lead)
        db.session.commit()

        body = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "where can I find the lead id?"},
            headers=self.headers,
        ).get_json()

        self.assertIn(f"#{lead.id} Raji", body["response"])

    def test_staff_chat_is_limited_to_own_profile_and_assigned_leads(self):
        staff = User(name="Current Staff", email="current.staff@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        other = User(name="Other Employee", email="other.employee@example.com", role="staff", is_active=1, tenant_id=1)
        other.set_password("Staff@1234")
        db.session.add_all([staff, other])
        db.session.flush()
        db.session.add_all([
            Lead(name="My Assigned Lead", phone="9000000101", service="Course", assigned_to=staff.id, tenant_id=1),
            Lead(name="Other Assigned Lead", phone="9000000102", service="Course", assigned_to=other.id, tenant_id=1),
            Lead(name="Unassigned Lead", phone="9000000103", service="Course", tenant_id=1),
        ])
        db.session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(staff.id))}"}

        employees = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show all employee details in a table"}, headers=headers,
        )
        leads = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show all leads in a table"}, headers=headers,
        )

        self.assertEqual(employees.status_code, 200)
        employee_body = employees.get_json()
        self.assertEqual(employee_body["row_count"], 1)
        self.assertEqual([row["name"] for row in employee_body["structured"]["table"]["rows"]], ["Current Staff"])
        self.assertNotIn("Other Employee", str(employee_body))

        self.assertEqual(leads.status_code, 200)
        lead_body = leads.get_json()
        self.assertEqual(lead_body["structured"]["metrics"][0]["value"], 1)
        self.assertEqual([row["name"] for row in lead_body["structured"]["table"]["rows"]], ["My Assigned Lead"])
        self.assertNotIn("Other Assigned Lead", str(lead_body))
        self.assertNotIn("Unassigned Lead", str(lead_body))

    @patch("routes.ai_copilot.llm_json")
    def test_staff_profile_remains_self_scoped_when_llm_planner_selects_employees(self, llm_json):
        staff = User(name="Planned Staff", email="planned.staff@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        other = User(name="Hidden Staff", email="hidden.staff@example.com", role="staff", is_active=1, tenant_id=1)
        other.set_password("Staff@1234")
        db.session.add_all([staff, other])
        db.session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(staff.id))}"}
        llm_json.side_effect = [
            {"tool": "employees", "query": "show every employee in a table"},
            None,
        ]

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show all employee details"}, headers=headers,
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual([row["name"] for row in body["structured"]["table"]["rows"]], ["Planned Staff"])
        self.assertNotIn("Hidden Staff", str(body))

    @patch("routes.ai_copilot.llm_json")
    def test_staff_is_told_when_a_chat_question_exceeds_their_boundary(self, llm_json):
        staff = User(name="Boundary Staff", email="boundary.staff@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        other = User(name="Private Employee", email="private.employee@example.com", role="staff", is_active=1, tenant_id=1)
        other.set_password("Staff@1234")
        db.session.add_all([staff, other])
        db.session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(staff.id))}"}
        llm_json.side_effect = [
            {"tool": "leads", "query": "show Private Employee leads", "scope": "named", "owner_requested": True, "owner_id": None},
            {"tool": "employees", "query": "show all employees", "scope": "all", "owner_requested": False, "owner_id": None},
        ]

        named_response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show Private Employee's leads"}, headers=headers,
        )
        company_response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show all employees"}, headers=headers,
        )

        self.assertEqual(named_response.status_code, 200)
        self.assertEqual(company_response.status_code, 200)
        for response in (named_response, company_response):
            body = response.get_json()
            self.assertEqual(body["intent"], "permission_limited")
            self.assertIn("only have permission to view your own profile", body["response"])
            self.assertNotIn("Private Employee", body["response"])

    def test_staff_chat_scopes_granted_campaign_and_workflow_access_to_creator(self):
        staff = User(name="Creator Staff", email="creator.staff@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        other = User(name="Other Creator", email="other.creator@example.com", role="staff", is_active=1, tenant_id=1)
        other.set_password("Staff@1234")
        db.session.add_all([staff, other])
        db.session.flush()
        db.session.add_all([
            RolePermission(tenant_id=1, role="staff", page_key="campaigns", action="view", allowed=1),
            RolePermission(tenant_id=1, role="staff", page_key="workflows", action="view", allowed=1),
            Campaign(name="My Campaign", channel="email", audience="leads", message_body="Hello", created_by=staff.id, tenant_id=1),
            Campaign(name="Other Campaign", channel="email", audience="leads", message_body="Hello", created_by=other.id, tenant_id=1),
            WorkflowRule(name="My Workflow", actions="[]", created_by=staff.id, tenant_id=1),
            WorkflowRule(name="Other Workflow", actions="[]", created_by=other.id, tenant_id=1),
        ])
        db.session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(staff.id))}"}

        campaigns = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show campaigns in a table"}, headers=headers,
        ).get_json()
        workflows = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show workflows in a table"}, headers=headers,
        ).get_json()

        self.assertEqual([row["name"] for row in campaigns["structured"]["table"]["rows"]], ["My Campaign"])
        self.assertNotIn("Other Campaign", str(campaigns))
        self.assertEqual([row["name"] for row in workflows["structured"]["table"]["rows"]], ["My Workflow"])
        self.assertNotIn("Other Workflow", str(workflows))

    def test_admin_chat_retains_organization_wide_access(self):
        staff = User(name="Visible Staff", email="visible.staff@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        db.session.add(staff)
        db.session.flush()
        db.session.add(Lead(name="Organization Lead", phone="9000000199", service="Project", assigned_to=staff.id, tenant_id=1))
        db.session.commit()

        employees = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show all employees in a table"}, headers=self.headers,
        ).get_json()
        leads = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show all leads in a table"}, headers=self.headers,
        ).get_json()

        self.assertIn("Visible Staff", [row["name"] for row in employees["structured"]["table"]["rows"]])
        self.assertIn("Organization Lead", [row["name"] for row in leads["structured"]["table"]["rows"]])

    @patch("routes.ai_copilot.llm_json")
    def test_admin_generic_lead_query_does_not_request_employee_name(self, llm_json):
        db.session.add(Lead(name="Workspace Lead", phone="9000000200", service="Course", tenant_id=1))
        db.session.commit()
        llm_json.side_effect = [
            {"tool": "leads", "query": "show all leads in a table", "scope": "named", "owner_requested": True, "owner_id": None},
            None,
        ]

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show all leads in a table"}, headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertNotIn("employee", body["response"].lower())
        self.assertIn("Workspace Lead", [row["name"] for row in body["structured"]["table"]["rows"]])

    @patch("routes.ai_copilot.llm_json")
    def test_admin_can_query_only_one_named_employees_leads(self, llm_json):
        vinita = User(name="Vinita", email="vinita@example.com", role="staff", is_active=1, tenant_id=1)
        vinita.set_password("Staff@1234")
        other = User(name="Other Staff", email="another.staff@example.com", role="staff", is_active=1, tenant_id=1)
        other.set_password("Staff@1234")
        db.session.add_all([vinita, other])
        db.session.flush()
        db.session.add_all([
            Lead(name="Vinita Lead One", phone="9000000201", service="Course", assigned_to=vinita.id, tenant_id=1),
            Lead(name="Vinita Lead Two", phone="9000000202", service="Project", assigned_to=vinita.id, tenant_id=1),
            Lead(name="Other Staff Lead", phone="9000000203", service="Course", assigned_to=other.id, tenant_id=1),
        ])
        db.session.commit()
        llm_json.side_effect = [
            {"tool": "leads", "query": "show Vinita's leads in a table", "owner_requested": True, "owner_id": vinita.id},
            None,
        ]

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "I need to know only Vinita's leads"}, headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["structured"]["metrics"][0]["value"], 2)
        self.assertIn("assigned to Vinita", body["response"])
        self.assertCountEqual(
            [row["name"] for row in body["structured"]["table"]["rows"]],
            ["Vinita Lead One", "Vinita Lead Two"],
        )
        self.assertNotIn("Other Staff Lead", str(body))

    @patch("routes.ai_copilot.llm_json")
    def test_admin_named_employee_filter_applies_to_customers_and_tasks(self, llm_json):
        owner = User(name="Priya Owner", email="priya@example.com", role="staff", is_active=1, tenant_id=1)
        other = User(name="Other Owner", email="other.owner@example.com", role="staff", is_active=1, tenant_id=1)
        owner.set_password("Staff@1234")
        other.set_password("Staff@1234")
        db.session.add_all([owner, other])
        db.session.flush()
        owner_lead = Lead(name="Priya Source Lead", phone="9000000301", service="Course", assigned_to=owner.id, tenant_id=1)
        other_lead = Lead(name="Other Source Lead", phone="9000000302", service="Course", assigned_to=other.id, tenant_id=1)
        db.session.add_all([owner_lead, other_lead])
        db.session.flush()
        db.session.add_all([
            Customer(lead_id=owner_lead.id, name="Priya Customer", phone="9000000301", service="Course", assigned_to=owner.id, tenant_id=1),
            Customer(lead_id=other_lead.id, name="Hidden Customer", phone="9000000302", service="Course", assigned_to=other.id, tenant_id=1),
            Task(title="Priya Task", assigned_to=owner.id, created_by=self.user_id, tenant_id=1),
            Task(title="Hidden Task", assigned_to=other.id, created_by=self.user_id, tenant_id=1),
        ])
        db.session.commit()
        llm_json.side_effect = [
            {"tool": "customers", "query": "show customers", "scope": "none", "owner_requested": False, "owner_id": None},
            None,
            {"tool": "tasks", "query": "show tasks", "scope": "none", "owner_requested": False, "owner_id": None},
            None,
        ]

        customers = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show Priya Owner's customers in a table"}, headers=self.headers,
        ).get_json()
        tasks = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show Priya Owner's tasks in a table"}, headers=self.headers,
        ).get_json()

        self.assertEqual([row["name"] for row in customers["structured"]["table"]["rows"]], ["Priya Customer"])
        self.assertNotIn("Hidden Customer", str(customers))
        self.assertEqual([row["title"] for row in tasks["structured"]["table"]["rows"]], ["Priya Task"])
        self.assertNotIn("Hidden Task", str(tasks))

    @patch("routes.ai_copilot.llm_json", return_value=None)
    def test_vague_read_prompt_returns_scoped_overview_without_clarification(self, _llm_json):
        db.session.add(Lead(name="Overview Lead", phone="9000000399", service="Course", tenant_id=1))
        db.session.commit()

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "What should I know?"}, headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["intent"], "database_query")
        self.assertEqual(body["structured"]["metrics"][0]["value"], 1)
        self.assertNotEqual(body["response_format"], "clarification")

    @patch("routes.ai_copilot.llm_json")
    def test_llm_synthesis_cannot_replace_verified_database_answer(self, llm_json):
        db.session.add(Lead(name="Verified Lead", phone="9000000401", service="Course", tenant_id=1))
        db.session.commit()
        llm_json.side_effect = [
            {"tool": "leads", "query": "analyze leads", "scope": "none", "owner_requested": False, "owner_id": None},
            {"answer": "There are 999 imaginary leads.", "insights": [], "actions": []},
        ]

        body = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Analyze our leads"}, headers=self.headers,
        ).get_json()

        self.assertIn("1 lead", body["response"])
        self.assertNotIn("999", body["response"])
        self.assertIn("permission-scoped CRM data", body["structured"]["notes"][-1])

    @patch("routes.ai_copilot.llm_json")
    def test_greeting_is_friendly_and_does_not_query_the_database_planner(self, llm_json):
        body = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Hello"}, headers=self.headers,
        ).get_json()

        self.assertEqual(body["intent"], "conversation")
        self.assertIn("Hello Admin!", body["response"])
        self.assertIn("How can I help", body["response"])
        llm_json.assert_not_called()

    def test_common_typos_still_return_requested_employee_phone_and_lead_name(self):
        staff = User(name="Phone Staff", email="phone.staff@example.com", phone="9876543210", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        db.session.add_all([
            staff,
            Lead(name="Today Lead", phone="9000000402", service="Course", tenant_id=1),
        ])
        db.session.commit()

        employees = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "i need th etotal employees list with name and phon numebr"}, headers=self.headers,
        ).get_json()
        leads = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "i need today added lead anme"}, headers=self.headers,
        ).get_json()

        self.assertIn("Phone Staff", employees["response"])
        self.assertIn("9876543210", employees["response"])
        self.assertIn("Today Lead", leads["response"])

    @patch("routes.ai_copilot.llm_json")
    def test_explicit_staff_task_question_overrides_wrong_overview_route(self, llm_json):
        staff = User(name="Task Staff", email="task.staff@example.com", role="staff", is_active=1, tenant_id=1)
        staff.set_password("Staff@1234")
        db.session.add(staff)
        db.session.flush()
        db.session.add_all([
            Task(title="Completed work", status="done", assigned_to=staff.id, created_by=self.user_id, tenant_id=1),
            Task(title="Open work", status="pending", assigned_to=staff.id, created_by=self.user_id, tenant_id=1),
        ])
        db.session.commit()
        llm_json.return_value = {
            "tool": "overview", "query": "all staff complete all tasks?", "tone": "professional",
            "scope": "all", "owner_requested": False, "owner_id": None,
        }

        body = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Did all staff complete all tasks?"}, headers=self.headers,
        ).get_json()

        self.assertIn("No.", body["response"])
        self.assertIn("1 of 2", body["response"])
        self.assertEqual(body["structured"]["agent"]["tool"], "tasks")
        self.assertEqual(body["structured"]["tone"], "professional")
        self.assertIn("Task Staff: 1 of 2 completed", str(body["structured"]["sections"]))

    @patch("routes.ai_copilot.llm_json")
    def test_one_turn_can_execute_multiple_permission_scoped_queries(self, llm_json):
        lead = Lead(name="Combined Lead", phone="9000000555", service="Course", tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        db.session.add(Customer(lead_id=lead.id, name="Combined Customer", phone="9000000556", service="Course", tenant_id=1))
        db.session.commit()
        llm_json.return_value = {
            "tone": "friendly",
            "queries": [
                {"tool": "leads", "query": "lead summary", "scope": "all", "owner_requested": False, "owner_id": None},
                {"tool": "customers", "query": "customer summary", "scope": "all", "owner_requested": False, "owner_id": None},
            ],
        }

        body = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Please give me leads and customers summary"}, headers=self.headers,
        ).get_json()

        self.assertEqual(body["structured"]["query_count"], 2)
        self.assertEqual(body["structured"]["agent"]["mode"], "multi-query-planner")
        self.assertEqual(body["structured"]["tone"], "friendly")
        self.assertIn("leads", body["sources"])
        self.assertIn("customers", body["sources"])

    @patch("routes.ai_copilot.llm_json")
    def test_admin_can_query_safe_business_dataset_without_raw_sql(self, llm_json):
        db.session.add_all([
            Lead(name="Dataset Lead One", phone="9000000561", service="Course", tenant_id=1),
            Lead(name="Dataset Lead Two", phone="9000000562", service="Course", tenant_id=1),
        ])
        db.session.commit()
        llm_json.return_value = {
            "tool": "records", "dataset": "leads", "operation": "count", "filters": [],
            "query": "count records in leads", "scope": "all", "owner_requested": False, "owner_id": None,
        }

        body = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Count records in the leads dataset"}, headers=self.headers,
        ).get_json()

        self.assertIn("2 matching leads records", body["response"])
        self.assertEqual(body["structured"]["agent"]["tool"], "records")
        self.assertNotIn("password", str(body).lower())

    def test_memory_metadata_is_saved_for_follow_up_retrieval(self):
        db.session.add(Lead(name="Memory Lead", phone="9000000571", service="Course", tenant_id=1))
        db.session.commit()

        body = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show leads professionally"}, headers=self.headers,
        ).get_json()
        row = AIInteraction.query.filter_by(conversation_id=body["conversation_id"]).one()
        stored = __import__("json").loads(row.response_data)

        self.assertEqual(stored["memory"]["tool"], "leads")
        self.assertIn("leads", stored["memory"]["topics"])
        self.assertEqual(stored["memory"]["tone"], "professional")

    @patch("routes.ai_copilot.llm_json")
    def test_overall_status_uses_overview_when_model_returns_an_invalid_tool(self, llm_json):
        db.session.add(Lead(name="Status Lead", phone="9000000403", service="Course", tenant_id=1))
        db.session.commit()
        llm_json.return_value = {"tool": "clarification", "missing_fields": ["area"]}

        body = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "what are the overall status?"}, headers=self.headers,
        ).get_json()

        self.assertEqual(body["intent"], "database_query")
        self.assertEqual(body["structured"]["title"], "CRM business overview")
        self.assertEqual(body["structured"]["metrics"][0]["value"], 1)

    @patch("routes.ai_copilot.llm_json", return_value=None)
    def test_planner_failure_uses_scoped_local_database_query(self, _llm_json):
        db.session.add(Lead(name="Must Not Leak", phone="9000000299", service="Course", tenant_id=1))
        db.session.commit()

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "How many leads are in the CRM?"}, headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["structured"]["metrics"][0]["value"], 1)
        self.assertEqual(body["model"], "local-database-planner")
        self.assertEqual(body["structured"]["agent"]["mode"], "local-database-query")

    @patch("routes.ai_copilot.llm_json", return_value=None)
    def test_local_planner_never_broadens_an_unknown_employee_query(self, _llm_json):
        db.session.add(Lead(name="Must Not Leak", phone="9000000299", service="Course", tenant_id=1))
        db.session.commit()

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Show Vinita's leads"}, headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["intent"], "clarification")
        self.assertNotIn("Must Not Leak", str(response.get_json()))

    def test_unavailable_groq_model_uses_configured_model_fallback(self):
        calls = []
        request_options = []

        class ModelNotFound(Exception):
            status_code = 404
            body = {"error": {"code": "model_not_found"}}

        class Completions:
            @staticmethod
            def create(**kwargs):
                calls.append(kwargs["model"])
                request_options.append(kwargs)
                if len(calls) == 1:
                    raise ModelNotFound()
                message = types.SimpleNamespace(content='{"tool":"leads","query":"show leads","owner_requested":false,"owner_id":null}')
                return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)])

        class FakeGroq:
            def __init__(self, api_key):
                self.chat = types.SimpleNamespace(completions=Completions())

        self.app.config.update(
            TESTING=False,
            GROQ_API_KEY="test-key",
            GROQ_MODEL="retired-model",
            GROQ_FALLBACK_MODELS=["openai/gpt-oss-120b"],
        )
        with patch.dict(sys.modules, {"groq": types.SimpleNamespace(Groq=FakeGroq)}):
            result = real_llm_json("planner", {"question": "show leads"})

        self.assertEqual(calls, ["retired-model", "openai/gpt-oss-120b"])
        self.assertEqual(result["tool"], "leads")
        self.assertEqual(request_options[-1]["response_format"], {"type": "json_object"})
        self.assertEqual(request_options[-1]["reasoning_format"], "hidden")

    def test_known_retired_groq_model_is_replaced_before_request(self):
        calls = []

        class Completions:
            @staticmethod
            def create(**kwargs):
                calls.append(kwargs["model"])
                message = types.SimpleNamespace(content='{"tool":"leads","query":"show leads"}')
                return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)])

        class FakeGroq:
            def __init__(self, api_key):
                self.chat = types.SimpleNamespace(completions=Completions())

        self.app.config.update(
            TESTING=False,
            GROQ_API_KEY="test-key",
            GROQ_MODEL="llama-3.3-70b-versatile",
            GROQ_FALLBACK_MODELS=["qwen/qwen3.6-27b"],
        )
        with patch.dict(sys.modules, {"groq": types.SimpleNamespace(Groq=FakeGroq)}):
            result = real_llm_json("planner", {"question": "show leads"})

        self.assertEqual(calls, ["openai/gpt-oss-120b"])
        self.assertEqual(result["tool"], "leads")

    def test_openai_responses_api_is_primary_when_configured(self):
        class FakeResponse:
            @staticmethod
            def raise_for_status():
                return None

            @staticmethod
            def json():
                return {
                    "output": [{
                        "content": [{
                            "type": "output_text",
                            "text": '{"tool":"tasks","query":"all staff tasks"}',
                        }],
                    }],
                }

        self.app.config.update(
            TESTING=False,
            OPENAI_API_KEY="test-openai-key",
            OPENAI_MODEL="gpt-5-mini",
            OPENAI_TIMEOUT_SECONDS=17,
            GROQ_API_KEY="test-groq-key",
        )
        with patch("routes.ai_copilot.requests.post", return_value=FakeResponse()) as post:
            result = real_llm_json("Return JSON", {"question": "all staff complete all tasks?"})

        self.assertEqual(result["tool"], "tasks")
        request = post.call_args
        self.assertEqual(request.args[0], "https://api.openai.com/v1/responses")
        self.assertEqual(request.kwargs["json"]["model"], "gpt-5-mini")
        self.assertEqual(request.kwargs["json"]["text"], {"format": {"type": "json_object"}})
        self.assertEqual(request.kwargs["timeout"], 17)

    def test_model_json_parser_ignores_reasoning_and_markdown_wrappers(self):
        content = '<think>private reasoning</think>\nHere is the result:\n```json\n{"tool":"leads","query":"Vinita leads"}\n```'

        result = parse_llm_json(content)

        self.assertEqual(result, {"tool": "leads", "query": "Vinita leads"})

    @patch("routes.ai_copilot.llm_json")
    def test_nested_model_query_counts_current_workspace_leads(self, llm):
        db.session.add(Tenant(id=2,name="Other workspace",slug="other",status="active"))
        db.session.add_all([Lead(name="Ours",phone="9000000901",service="Course",tenant_id=1), Lead(name="Theirs",phone="9000000902",service="Course",tenant_id=2)])
        db.session.commit()
        llm.return_value={"tool":"records","query":{"dataset":"leads","operation":"count","filters":[]},"owner_requested":False,"owner_id":None,"scope":"none"}
        response=self.client.post("/api/ai-chat/ask",json={"prompt":"Count matching leads in a dataset"},headers=self.headers)
        self.assertEqual(response.status_code,200)
        body=response.get_json()
        self.assertEqual(body["intent"],"database_query")
        self.assertEqual(body["structured"]["metrics"][0]["value"],1)
        self.assertNotIn("Theirs",str(body))

    @patch("routes.ai_copilot.llm_json",return_value=None)
    def test_workspace_name_uses_signed_in_workspace_without_employee_lookup(self, llm):
        response=self.client.post("/api/ai-chat/ask",json={"prompt":"What is my workspace name?"},headers=self.headers)
        self.assertEqual(response.status_code,200)
        self.assertIn("Test Tenant",response.get_json()["response"])
        self.assertEqual(response.get_json()["intent"],"database_query")
        llm.assert_not_called()

    @patch("routes.ai_copilot.llm_json")
    def test_exact_lead_count_question_uses_workspace_records(self, llm):
        db.session.add(Lead(name="Count Example",phone="9000000955",service="Course",tenant_id=1))
        db.session.commit()
        llm.side_effect=AssertionError("Simple counts must not call a model")
        body=self.client.post("/api/ai-chat/ask",json={"prompt":"how many leads we have"},headers=self.headers).get_json()
        self.assertEqual(body["intent"],"database_query")
        self.assertEqual(body["structured"]["metrics"][0]["value"],1)

    def test_planner_payload_preserves_complete_json_larger_than_old_limit(self):
        from routes.ai_copilot import openai_json
        self.app.config["OPENAI_API_KEY"]="fake-test-key"
        payload={"question":"show leads","catalogue":"x"*20000}
        response=unittest.mock.Mock()
        response.json.return_value={"output":[{"content":[{"type":"output_text","text":"{}"}]}]}
        with self.app.test_request_context(),patch("routes.ai_copilot.requests.post",return_value=response) as post,patch("routes.ai_copilot.record_usage"):
            openai_json("Return JSON",payload)
        encoded=post.call_args.kwargs["json"]["input"][1]["content"]
        import json
        self.assertEqual(json.loads(encoded),payload)

    def test_empty_model_response_uses_next_configured_model(self):
        calls = []

        class Completions:
            @staticmethod
            def create(**kwargs):
                calls.append(kwargs["model"])
                content = "" if len(calls) == 1 else '{"tool":"leads","query":"show leads"}'
                return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=content))])

        class FakeGroq:
            def __init__(self, api_key):
                self.chat = types.SimpleNamespace(completions=Completions())

        self.app.config.update(
            TESTING=False,
            GROQ_API_KEY="test-key",
            GROQ_MODEL="first-model",
            GROQ_FALLBACK_MODELS=["second-model"],
        )
        with patch.dict(sys.modules, {"groq": types.SimpleNamespace(Groq=FakeGroq)}):
            result = real_llm_json("planner", {"question": "show leads"})

        self.assertEqual(calls, ["first-model", "second-model"])
        self.assertEqual(result["tool"], "leads")


if __name__ == "__main__":
    unittest.main()
