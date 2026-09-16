import json
import os
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-ai-write-actions-secret"
os.environ["JWT_SECRET_KEY"] = "test-ai-write-actions-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import AIActionLog, Lead, RolePermission, Task, Tenant, User


class AIWriteActionsTestCase(unittest.TestCase):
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
        self.staff = User(name="Staff", email="staff@example.com", role="staff", is_active=1, tenant_id=1)
        self.staff.set_password("Staff@1234")
        db.session.add_all([self.admin, self.staff])
        db.session.commit()

        self.task = Task(title="Call the vendor", priority="Medium", status="pending", assigned_to=self.staff.id, created_by=self.staff.id, tenant_id=1)
        self.lead = Lead(name="Prospective Client", phone="9000000501", service="Course", tag="warm", assigned_to=self.staff.id, tenant_id=1)
        db.session.add_all([self.task, self.lead])
        db.session.commit()

        self.client = self.app.test_client()
        self.admin_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.admin.id))}"}
        self.staff_headers = {"Authorization": f"Bearer {create_access_token(identity=str(self.staff.id))}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def make_pending_action(self, tool, target_type, target_id, changes, requested_by):
        action = AIActionLog(
            conversation_id="conv-1", requested_by=requested_by, tool=tool, target_type=target_type,
            target_id=target_id, payload=json.dumps(changes), summary="Test pending action", status="proposed", tenant_id=1,
        )
        db.session.add(action)
        db.session.commit()
        return action

    # --- propose (via /ai-chat/ask with a mocked planner) -----------------

    @patch("routes.ai_copilot.llm_json")
    def test_propose_task_update_creates_a_pending_ai_action_log(self, llm_json_mock):
        llm_json_mock.side_effect = lambda system_prompt, payload: (
            {"tool": "task_update", "record_id": self.task.id, "changes": {"priority": "High"}}
            if "planning component" in system_prompt else None
        )

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Bump the vendor call task to high priority"}, headers=self.staff_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AIActionLog.query.count(), 1)
        action = AIActionLog.query.one()
        self.assertEqual(action.status, "proposed")
        self.assertEqual(action.target_id, self.task.id)
        self.assertEqual(json.loads(action.payload), {"priority": "High"})
        pending = response.get_json()["structured"]["pending_action"]
        self.assertEqual(pending["id"], action.id)
        self.assertEqual(pending["target_page"], "tasks")
        self.assertEqual(pending["target_action"], "update")
        # Untouched until confirmed.
        self.assertEqual(db.session.get(Task, self.task.id).priority, "Medium")

    @patch("routes.ai_copilot.llm_json")
    def test_lead_update_to_won_is_refused_without_creating_a_pending_action(self, llm_json_mock):
        llm_json_mock.side_effect = lambda system_prompt, payload: (
            {"tool": "lead_update", "record_id": self.lead.id, "changes": {"status": "won"}}
            if "planning component" in system_prompt else None
        )

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Mark this lead as won"}, headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AIActionLog.query.count(), 0)
        self.assertIn("not supported", response.get_json()["response"].lower())

    @patch("routes.ai_copilot.llm_json")
    def test_disallowed_lead_fields_are_filtered_out_of_the_proposed_change(self, llm_json_mock):
        llm_json_mock.side_effect = lambda system_prompt, payload: (
            {"tool": "lead_update", "record_id": self.lead.id, "changes": {"deal_value": 999999, "tag": "hot"}}
            if "planning component" in system_prompt else None
        )

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Set this lead's deal value and tag"}, headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)
        action = AIActionLog.query.one()
        self.assertEqual(json.loads(action.payload), {"tag": "hot"})

    # --- confirm / cancel ---------------------------------------------------

    def test_confirm_executes_the_task_update_and_marks_the_action_executed(self):
        action = self.make_pending_action("task_update", "task", self.task.id, {"priority": "High"}, self.staff.id)

        response = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(db.session.get(Task, self.task.id).priority, "High")
        refreshed = db.session.get(AIActionLog, action.id)
        self.assertEqual(refreshed.status, "executed")
        self.assertIsNotNone(refreshed.executed_at)

    def test_confirm_is_denied_when_permission_was_revoked_after_proposal(self):
        action = self.make_pending_action("task_update", "task", self.task.id, {"priority": "High"}, self.staff.id)
        db.session.add(RolePermission(role="staff", page_key="tasks", action="update", allowed=0))
        db.session.commit()

        response = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(db.session.get(AIActionLog, action.id).status, "rejected")
        self.assertEqual(db.session.get(Task, self.task.id).priority, "Medium")

    def test_confirm_fails_when_the_target_is_no_longer_in_the_requesters_scope(self):
        other_staff = User(name="Other Staff", email="other@example.com", role="staff", is_active=1, tenant_id=1)
        other_staff.set_password("Staff@1234")
        db.session.add(other_staff)
        db.session.commit()
        other_task = Task(title="Someone else's task", assigned_to=other_staff.id, created_by=other_staff.id, tenant_id=1)
        db.session.add(other_task)
        db.session.commit()
        action = self.make_pending_action("task_update", "task", other_task.id, {"priority": "High"}, self.staff.id)

        response = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(db.session.get(AIActionLog, action.id).status, "failed")

    def test_confirming_twice_is_rejected(self):
        action = self.make_pending_action("task_update", "task", self.task.id, {"priority": "High"}, self.staff.id)

        first = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers)
        second = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)

    def test_cancel_blocks_a_later_confirm(self):
        action = self.make_pending_action("task_update", "task", self.task.id, {"priority": "High"}, self.staff.id)

        cancelled = self.client.post(f"/api/ai-chat/actions/{action.id}/cancel", headers=self.staff_headers)
        confirm_after_cancel = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers)

        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(db.session.get(AIActionLog, action.id).status, "cancelled")
        self.assertEqual(confirm_after_cancel.status_code, 409)
        self.assertEqual(db.session.get(Task, self.task.id).priority, "Medium")

    @patch("services.lead_scoring_service.classify_lead")
    def test_confirm_executes_a_lead_update_within_the_safe_field_set(self, classify_lead_mock):
        # The confirm endpoint rescores the lead after applying the change (notes affect the
        # scoring signature), which otherwise calls the real Groq API when GROQ_API_KEY is set
        # in the environment. Mock it so this test's outcome doesn't depend on that.
        classify_lead_mock.return_value = {
            "tag": "hot",
            "score": 80,
            "reason": "Mocked: strong buying intent in notes.",
            "factors": "Notes indicate readiness to close",
            "next_best_action": "Call or WhatsApp now to close the deal.",
        }
        action = self.make_pending_action("lead_update", "lead", self.lead.id, {"tag": "hot", "notes": "Ready to close"}, self.admin.id)

        response = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.admin_headers)

        self.assertEqual(response.status_code, 200)
        refreshed_lead = db.session.get(Lead, self.lead.id)
        self.assertEqual(refreshed_lead.tag, "hot")
        self.assertEqual(refreshed_lead.notes, "Ready to close")

    def test_confirm_refuses_a_lead_update_to_won_even_stored_directly(self):
        action = self.make_pending_action("lead_update", "lead", self.lead.id, {"status": "won"}, self.admin.id)

        response = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.admin_headers)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(db.session.get(AIActionLog, action.id).status, "failed")
        self.assertNotEqual(db.session.get(Lead, self.lead.id).status, "won")


if __name__ == "__main__":
    unittest.main()
