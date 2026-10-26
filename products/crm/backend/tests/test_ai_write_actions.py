import json
import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-ai-write-actions-secret"
os.environ["JWT_SECRET_KEY"] = "test-ai-write-actions-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import AIActionLog, Lead, RolePermission, Task, Tenant, User, WorkflowRule


class AIWriteActionsTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(
            id=1, name="Test Tenant", slug="test-tenant", status="active",
            plan_code="premium", subscription_status="active",
        ))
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

    def use_fresh_lead_config(self):
        from models import CompanySettings
        from services.lead_customization_service import fresh_config
        db.session.add(CompanySettings(tenant_id=1, lead_customization_json=json.dumps(fresh_config())))
        db.session.commit()

    def use_strict_lead_config(self):
        from models import CompanySettings
        from services.lead_customization_service import FIELD_MAP, fresh_config
        configuration = fresh_config()
        form = configuration["forms"][0]
        existing = {field["key"] for field in form["fields"]}
        for key in ("email", "source", "status", "city", "notes", "service"):
            if key not in existing:
                form["fields"].append({**FIELD_MAP[key], "visible": True, "required": True, "placeholder": "", "options": []})
            else:
                next(field for field in form["fields"] if field["key"] == key)["required"] = True
        configuration["form_fields"] = form["fields"]
        db.session.add(CompanySettings(tenant_id=1, lead_customization_json=json.dumps(configuration)))
        db.session.commit()

    def use_course_lead_config(self):
        from models import CompanySettings
        from services.lead_customization_service import FIELD_MAP, fresh_config
        configuration = fresh_config()
        form = configuration["forms"][0]
        form["fields"].append({
            **FIELD_MAP["course_name"],
            "visible": True,
            "required": True,
            "placeholder": "Course name",
            "options": [],
        })
        configuration["form_fields"] = form["fields"]
        db.session.add(CompanySettings(tenant_id=1, lead_customization_json=json.dumps(configuration)))
        db.session.commit()

    def use_custom_course_lead_config(self):
        from models import CompanySettings
        from services.lead_customization_service import fresh_config
        configuration = fresh_config()
        form = configuration["forms"][0]
        form["fields"].append({
            "key": "cf_course_choice",
            "label": "Course Name",
            "type": "select",
            "active": True,
            "visible": True,
            "required": True,
            "help_text": "",
            "placeholder": "Choose course",
            "section": "",
            "default": None,
            "options": [
                {"key": "opt_data_science_analytics", "label": "Data Science and Data Analytics", "active": True},
                {"key": "opt_python", "label": "Python", "active": True},
            ],
            "show_detail": True,
            "show_table": False,
            "show_filter": False,
            "use_for_categories": False,
            "condition": None,
        })
        configuration["form_fields"] = form["fields"]
        db.session.add(CompanySettings(tenant_id=1, lead_customization_json=json.dumps(configuration)))
        db.session.commit()

    def use_duplicate_course_labels(self):
        from copy import deepcopy
        from models import CompanySettings
        self.use_custom_course_lead_config()
        settings=CompanySettings.query.filter_by(tenant_id=1).one()
        config=json.loads(settings.lead_customization_json)
        course=next(f for f in config["forms"][0]["fields"] if f["key"]=="cf_course_choice")
        course["options"].append({"key":"opt_gen_ai","label":"Gen Ai & Agentic Ai","active":True})
        historical={**deepcopy(course),"key":"cf_historical_course","type":"text","required":False,"options":[]}
        config["forms"].append({"key":"historical_leads","name":"Historical Leads","kind":"generic","enabled":False,"is_default":False,"fields":[historical]})
        config["form_fields"]=config["forms"][0]["fields"]
        settings.lead_customization_json=json.dumps(config)
        db.session.commit()

    def test_course_reply_uses_selected_form_not_historical_duplicate_label(self):
        self.use_duplicate_course_labels()
        first=self.client.post("/api/ai-chat/ask",json={"prompt":"i want to create a lead"},headers=self.admin_headers).get_json()
        second=self.client.post("/api/ai-chat/ask",json={"conversation_id":first["conversation_id"],"prompt":"Example Student, 9000000961"},headers=self.admin_headers).get_json()
        self.assertEqual(second["structured"]["pending_write"]["missing_fields"],["cf_course_choice"])
        self.assertIn("Gen Ai & Agentic Ai",second["response"])
        third=self.client.post("/api/ai-chat/ask",json={"conversation_id":first["conversation_id"],"prompt":"Gen AI & Agentic AI"},headers=self.admin_headers).get_json()
        self.assertEqual(third["status"],"awaiting_confirmation",third)
        fields=json.loads(AIActionLog.query.one().payload)["custom_fields"]
        self.assertEqual(fields,{"cf_course_choice":"opt_gen_ai"})
        self.assertEqual(Lead.query.filter_by(phone="9000000961").count(),0)

    def test_existing_broken_conversation_recovers_historical_course_alias(self):
        from models import AIInteraction
        self.use_duplicate_course_labels()
        pending={"tool":"lead_create","record_id":None,"changes":{"name":"Example Student","phone":"9000000962","custom_fields":{"cf_historical_course":"Gen AI & Agentic AI"}},"missing_fields":[]}
        row=AIInteraction(tenant_id=1,user_id=self.admin.id,conversation_id="broken-course",conversation_title="Lead",prompt="Gen AI & Agentic AI",response="Unknown custom field",status="clarification",intent="clarification",response_data=json.dumps({"pending_write":pending}))
        db.session.add(row);db.session.commit()
        body=self.client.post("/api/ai-chat/ask",json={"conversation_id":"broken-course","prompt":"Gen AI & Agentic AI"},headers=self.admin_headers).get_json()
        self.assertEqual(body["status"],"awaiting_confirmation",body)
        self.assertEqual(json.loads(AIActionLog.query.one().payload)["custom_fields"],{"cf_course_choice":"opt_gen_ai"})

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
        self.assertEqual(response.get_json()["role"], "assistant")
        self.assertEqual(response.get_json()["status"], "awaiting_confirmation")
        self.assertIn("action_confirmation", {block["type"] for block in response.get_json()["blocks"]})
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
    def test_editable_lead_fields_are_kept_and_system_fields_are_filtered(self, llm_json_mock):
        llm_json_mock.side_effect = lambda system_prompt, payload: (
            {"tool": "lead_update", "record_id": self.lead.id, "changes": {"deal_value": 999999, "tag": "hot", "ai_score": 100}}
            if "planning component" in system_prompt else None
        )

        response = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Set this lead's deal value and tag"}, headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)
        action = AIActionLog.query.one()
        self.assertEqual(json.loads(action.payload), {"deal_value": 999999, "tag": "hot"})

    def test_local_planner_creates_lead_when_external_ai_is_unavailable(self):
        from models import CompanySettings
        from services.lead_customization_service import fresh_config
        configuration = fresh_config()
        configuration["sources"].append({"key": "referral", "label": "Referral", "active": True})
        db.session.add(CompanySettings(tenant_id=1, lead_customization_json=json.dumps(configuration)))
        db.session.commit()
        response = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Add the lead Vinitha phone number is 7358237370 city is Chennai source is referral"},
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AIActionLog.query.count(), 1, response.get_json())
        action = AIActionLog.query.one()
        self.assertEqual(action.tool, "lead_create")
        self.assertEqual(json.loads(action.payload), {
            "name": "Vinitha", "phone": "7358237370", "source": "referral", "city": "Chennai",
        })
        confirmed = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.admin_headers)
        self.assertEqual(confirmed.status_code, 200)
        lead = Lead.query.filter_by(name="Vinitha", tenant_id=1).one()
        self.assertEqual(lead.phone, "7358237370")
        self.assertEqual(lead.city, "Chennai")

    def test_lead_create_accepts_natural_new_lead_wording(self):
        self.use_fresh_lead_config()
        response = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "I need to add the new lead name Apple and phone number is 9345276614"},
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200, response.get_json())
        action = AIActionLog.query.one()
        self.assertEqual(action.tool, "lead_create")
        self.assertEqual(json.loads(action.payload)["name"], "Apple")
        self.assertEqual(json.loads(action.payload)["phone"], "9345276614")

    def test_lead_create_treats_configured_values_case_insensitively(self):
        self.use_fresh_lead_config()
        response = self.client.post(
            "/api/ai-chat/ask",
            json={
                "prompt": (
                    "I need to add the new lead name Rajee and phone number is 9087654321 "
                    "source is WeBsItE status is NeW"
                ),
            },
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["status"], "awaiting_confirmation", response.get_json())
        changes = json.loads(AIActionLog.query.one().payload)
        self.assertEqual(changes["source"], "website")
        self.assertEqual(changes["status"], "new")

    def test_multiturn_lead_create_keeps_pending_intent(self):
        self.use_fresh_lead_config()
        first = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "I want to add a new fresh lead"},
            headers=self.admin_headers,
        )
        first_data = first.get_json()
        self.assertEqual(first.status_code, 200, first_data)
        self.assertEqual(first_data["status"], "clarification")
        self.assertEqual(
            first_data["structured"]["pending_write"]["tool"], "lead_create",
        )

        second = self.client.post(
            "/api/ai-chat/ask",
            json={
                "conversation_id": first_data["conversation_id"],
                "prompt": "name is Apple, phone number is 9345276614",
            },
            headers=self.admin_headers,
        )
        self.assertEqual(second.status_code, 200, second.get_json())
        action = AIActionLog.query.one()
        self.assertEqual(action.tool, "lead_create")
        self.assertEqual(json.loads(action.payload)["name"], "Apple")
        self.assertEqual(json.loads(action.payload)["phone"], "9345276614")

    def test_multiturn_lead_create_accepts_plain_name_phone_and_course(self):
        """Regression: an unlabelled course answer must not enter a clarification loop."""
        self.use_course_lead_config()
        first = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "I need to add a new lead"},
            headers=self.admin_headers,
        ).get_json()
        self.assertEqual(first["structured"]["pending_write"]["missing_fields"], ["name", "phone"])

        second = self.client.post(
            "/api/ai-chat/ask",
            json={
                "conversation_id": first["conversation_id"],
                "prompt": "rajee,9087654321",
            },
            headers=self.admin_headers,
        ).get_json()
        self.assertEqual(second["structured"]["pending_write"]["missing_fields"], ["course_name"])

        third_response = self.client.post(
            "/api/ai-chat/ask",
            json={
                "conversation_id": first["conversation_id"],
                "prompt": "dAtA sCiEnCe AnD dAtA aNaLyTiCs",
            },
            headers=self.admin_headers,
        )
        third = third_response.get_json()
        self.assertEqual(third_response.status_code, 200, third)
        self.assertEqual(third["status"], "awaiting_confirmation", third)
        action = AIActionLog.query.one()
        self.assertEqual(json.loads(action.payload), {
            "name": "rajee",
            "phone": "9087654321",
            "course_name": "dAtA sCiEnCe AnD dAtA aNaLyTiCs",
        })

    def test_multiturn_custom_dropdown_recovers_from_invalid_value(self):
        self.use_custom_course_lead_config()
        first = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "I need to add the new lead name Apple and phone number is 9345276614"},
            headers=self.admin_headers,
        ).get_json()
        self.assertEqual(first["structured"]["pending_write"]["missing_fields"], ["cf_course_choice"], first)
        self.assertIn("Data Science and Data Analytics", first["response"])

        invalid = self.client.post(
            "/api/ai-chat/ask",
            json={"conversation_id": first["conversation_id"], "prompt": "Unknown Course"},
            headers=self.admin_headers,
        ).get_json()
        self.assertEqual(invalid["structured"]["pending_write"]["missing_fields"], ["cf_course_choice"])
        self.assertNotIn("cf_course_choice", invalid["structured"]["pending_write"]["changes"].get("custom_fields", {}))

        final_response = self.client.post(
            "/api/ai-chat/ask",
            json={
                "conversation_id": first["conversation_id"],
                "prompt": "dAtA sCiEnCe AnD dAtA aNaLyTiCs",
            },
            headers=self.admin_headers,
        )
        final = final_response.get_json()
        self.assertEqual(final_response.status_code, 200, final)
        self.assertEqual(final["status"], "awaiting_confirmation", final)
        self.assertEqual(
            json.loads(AIActionLog.query.one().payload)["custom_fields"]["cf_course_choice"],
            "opt_data_science_analytics",
        )

    def test_multiturn_strict_lead_form_understands_status_source_and_interest(self):
        self.use_strict_lead_config()
        first = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Create a new lead name is Cherry and phoe number is 9874563210"},
            headers=self.admin_headers,
        ).get_json()
        self.assertIn("Status (choose: New", first["response"])
        self.assertIn("Source (choose: Website", first["response"])

        second_response = self.client.post(
            "/api/ai-chat/ask",
            json={
                "conversation_id": first["conversation_id"],
                "prompt": "status:new vini@gmail.com Chennai she is interested to join immediately whatsapp",
            },
            headers=self.admin_headers,
        )
        second = second_response.get_json()
        self.assertEqual(second_response.status_code, 200, second)
        self.assertEqual(second["structured"]["pending_write"]["missing_fields"], ["service"])
        self.assertIn("Interested In", second["response"])

        third_response = self.client.post(
            "/api/ai-chat/ask",
            json={"conversation_id": first["conversation_id"], "prompt": "Interested In Generative AI"},
            headers=self.admin_headers,
        )
        self.assertEqual(third_response.status_code, 200, third_response.get_json())
        action = AIActionLog.query.one()
        changes = json.loads(action.payload)
        self.assertEqual(changes["name"], "Cherry")
        self.assertEqual(changes["phone"], "9874563210")
        self.assertEqual(changes["status"], "new")
        self.assertEqual(changes["source"], "whatsapp")
        self.assertEqual(changes["email"], "vini@gmail.com")
        self.assertEqual(changes["city"], "Chennai")
        self.assertEqual(changes["service"], "Generative AI")
        self.assertEqual(changes["notes"], "she is interested to join immediately")

    def test_cross_tenant_question_is_refused_without_querying_records(self):
        response = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "How many employees are in another tenant?"},
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200, response.get_json())
        data = response.get_json()
        self.assertEqual(data["intent"], "permission_limited")
        self.assertIn("cannot view or count", data["response"].lower())
        self.assertNotIn("3 employee", data["response"].lower())

    def test_multiturn_task_create_accepts_a_plain_title_reply(self):
        first = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Create a new task"},
            headers=self.admin_headers,
        ).get_json()
        second = self.client.post(
            "/api/ai-chat/ask",
            json={"conversation_id": first["conversation_id"], "prompt": "Call Apple tomorrow"},
            headers=self.admin_headers,
        )

        self.assertEqual(second.status_code, 200, second.get_json())
        action = AIActionLog.query.one()
        self.assertEqual(action.tool, "task_create")
        self.assertEqual(json.loads(action.payload)["title"], "Call Apple tomorrow")

    def test_pending_write_is_scoped_to_the_same_user_and_conversation(self):
        first = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Create a new task"},
            headers=self.admin_headers,
        ).get_json()

        unrelated = self.client.post(
            "/api/ai-chat/ask",
            json={"conversation_id": first["conversation_id"], "prompt": "Call Apple"},
            headers=self.staff_headers,
        )

        self.assertEqual(unrelated.status_code, 404)
        self.assertEqual(AIActionLog.query.count(), 0)

    @patch("routes.ai_copilot.llm_json", side_effect=AssertionError("Campaign selection must not be guessed by a model"))
    def test_request_to_run_whatsapp_campaign_asks_which_one_then_proposes(self, _llm):
        from models import Campaign
        campaign=Campaign(name="Spring offer",channel="WhatsApp",status="draft",created_by=self.admin.id,tenant_id=1)
        db.session.add(campaign);db.session.commit()
        first=self.client.post("/api/ai-chat/ask",json={"prompt":"can you run the whatsapp campaigns"},headers=self.admin_headers).get_json()
        self.assertEqual(first["status"],"clarification",first)
        self.assertIn("Spring offer",first["response"])
        self.assertEqual(AIActionLog.query.count(),0)
        second=self.client.post("/api/ai-chat/ask",json={"conversation_id":first["conversation_id"],"prompt":"Spring offer"},headers=self.admin_headers).get_json()
        self.assertEqual(second["status"],"awaiting_confirmation",second)
        action=AIActionLog.query.one()
        self.assertEqual((action.tool,action.target_id),("campaign_send",campaign.id))
        self.assertEqual(db.session.get(Campaign,campaign.id).status,"draft")

    def test_campaign_request_cannot_list_another_tenants_campaign(self):
        from models import Campaign
        db.session.add(Tenant(id=2,name="Other",slug="other",status="active"))
        db.session.add(Campaign(name="Private offer",channel="WhatsApp",status="draft",created_by=self.admin.id,tenant_id=2))
        db.session.commit()
        body=self.client.post("/api/ai-chat/ask",json={"prompt":"can you run the whatsapp campaigns"},headers=self.admin_headers).get_json()
        self.assertEqual(body["status"],"clarification")
        self.assertNotIn("Private offer",body["response"])
        self.assertEqual(AIActionLog.query.count(),0)

    def test_campaign_without_send_permission_is_not_prepared(self):
        from routes import ai_copilot
        real_permission=ai_copilot.has_permission
        with patch.object(ai_copilot,"has_permission",side_effect=lambda user,page,action:False if (page,action)==("campaigns","send") else real_permission(user,page,action)):
            body=self.client.post("/api/ai-chat/ask",json={"prompt":"can you run the whatsapp campaigns"},headers=self.admin_headers).get_json()
        self.assertEqual(body["intent"],"permission_limited")
        self.assertEqual(AIActionLog.query.count(),0)

    def test_named_whatsapp_campaign_can_be_queued_only_after_confirmation(self):
        from models import Campaign
        campaign=Campaign(name="Spring offer",channel="WhatsApp",status="draft",created_by=self.admin.id,tenant_id=1)
        db.session.add(campaign);db.session.commit()
        body=self.client.post("/api/ai-chat/ask",json={"prompt":"Run campaign Spring offer"},headers=self.admin_headers).get_json()
        self.assertEqual(body["status"],"awaiting_confirmation",body)
        action=AIActionLog.query.one()
        with patch("routes.campaigns.validate_campaign",return_value=([],{})),patch("routes.campaigns.snapshot_campaign"):
            confirmed=self.client.post(f"/api/ai-chat/actions/{action.id}/confirm",headers=self.admin_headers)
        self.assertEqual(confirmed.status_code,200,confirmed.get_json())
        self.assertEqual(db.session.get(Campaign,campaign.id).status,"queued")

    def test_already_launched_campaign_cannot_be_queued_again(self):
        from models import Campaign
        campaign=Campaign(name="Already queued",channel="WhatsApp",status="queued",created_by=self.admin.id,tenant_id=1)
        db.session.add(campaign);db.session.commit()
        self.client.post("/api/ai-chat/ask",json={"prompt":"Run campaign Already queued"},headers=self.admin_headers)
        action=AIActionLog.query.one()
        with patch("routes.campaigns.snapshot_campaign") as snapshot:
            response=self.client.post(f"/api/ai-chat/actions/{action.id}/confirm",headers=self.admin_headers)
        self.assertEqual(response.status_code,400,response.get_json())
        snapshot.assert_not_called()
        self.assertEqual(db.session.get(Campaign,campaign.id).status,"queued")

    def test_new_read_question_is_not_consumed_as_pending_lead_field(self):
        first=self.client.post("/api/ai-chat/ask",json={"prompt":"Create a new lead"},headers=self.admin_headers).get_json()
        response=self.client.post("/api/ai-chat/ask",json={"conversation_id":first["conversation_id"],"prompt":"How many leads are in my workspace?"},headers=self.admin_headers)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.get_json()["intent"],"database_query")
        self.assertEqual(AIActionLog.query.count(),0)

    def test_nested_write_arguments_can_edit_customer_by_email(self):
        from models import Customer
        source=Lead(name="Source",phone="9000000910",service="Course",tenant_id=1)
        db.session.add(source);db.session.flush()
        customer=Customer(lead_id=source.id,name="Customer Example",service="Course",phone="9000000911",email="customer@example.invalid",tenant_id=1,assigned_to=self.admin.id)
        db.session.add(customer);db.session.commit()
        plan={"tool":"customer_update","arguments":{"changes":{"company":"Example Company"}}}
        with patch("routes.ai_copilot.llm_json",return_value=plan):
            response=self.client.post("/api/ai-chat/ask",json={"prompt":"Edit customer customer@example.invalid company to Example Company"},headers=self.admin_headers)
        self.assertEqual(response.status_code,200,response.get_json())
        action=AIActionLog.query.one()
        self.assertEqual(action.target_id,customer.id)
        confirmed=self.client.post(f"/api/ai-chat/actions/{action.id}/confirm",headers=self.admin_headers)
        self.assertEqual(confirmed.status_code,200,confirmed.get_json())
        self.assertEqual(db.session.get(Customer,customer.id).company,"Example Company")

    def test_local_planner_updates_and_deletes_lead_by_exact_name(self):
        update = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Update lead Prospective Client city to Bengaluru deal value to 50000"},
            headers=self.admin_headers,
        )
        self.assertEqual(update.status_code, 200)
        action = AIActionLog.query.one()
        self.assertEqual(json.loads(action.payload), {"city": "Bengaluru", "deal_value": 50000})
        confirmed = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.admin_headers)
        self.assertEqual(confirmed.status_code, 200, confirmed.get_json())
        self.assertEqual(db.session.get(Lead, self.lead.id).city, "Bengaluru")

        deleted = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Delete lead Prospective Client"}, headers=self.admin_headers,
        )
        delete_action = AIActionLog.query.filter_by(tool="lead_delete").one()
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.post(f"/api/ai-chat/actions/{delete_action.id}/confirm", headers=self.admin_headers).status_code, 200)
        deleted_lead_id = delete_action.target_id
        self.assertIsNone(db.session.get(Lead, deleted_lead_id))

    def test_natural_lead_delete_resolves_phone_without_exposing_internal_id(self):
        self.lead.name = "Vini"
        self.lead.phone = "7358237370"
        db.session.commit()

        proposed = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "i need to delete the name vini, phone number 7358237370 lead can u do that?"},
            headers=self.admin_headers,
        )

        self.assertEqual(proposed.status_code, 200, proposed.get_json())
        action = AIActionLog.query.one()
        self.assertEqual(action.tool, "lead_delete")
        self.assertEqual(action.target_id, self.lead.id)
        self.assertEqual(action.summary, "Delete lead 'Vini'")
        self.assertNotIn("numeric ID", proposed.get_json()["response"])

    def test_natural_lead_rename_resolves_name_and_extracts_new_name(self):
        self.lead.name = "Vinitha"
        db.session.commit()

        proposed = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "can u update the name lead in vinitha to vini"},
            headers=self.admin_headers,
        )

        self.assertEqual(proposed.status_code, 200, proposed.get_json())
        action = AIActionLog.query.one()
        self.assertEqual(action.target_id, self.lead.id)
        self.assertEqual(json.loads(action.payload), {"name": "Vini"})
        self.assertEqual(action.summary, "Update lead 'Vinitha'")

    def test_completed_lead_rename_replaces_confirmation_message(self):
        self.lead.name = "Prem"
        db.session.commit()

        proposed = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "can u update the lead name prem to won"},
            headers=self.admin_headers,
        )
        self.assertEqual(proposed.status_code, 200)
        action = AIActionLog.query.one()
        self.assertEqual(json.loads(action.payload), {"name": "Won"})

        confirmed = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.admin_headers)
        self.assertEqual(confirmed.status_code, 200, confirmed.get_json())
        self.assertEqual(db.session.get(Lead, self.lead.id).name, "Won")

        history = self.client.get(
            "/api/ai-chat/history",
            query_string={"conversation_id": proposed.get_json()["conversation_id"]},
            headers=self.admin_headers,
        ).get_json()
        completed = history[0]
        self.assertEqual(completed["status"], "executed")
        self.assertEqual(completed["structured"]["notes"], [])
        self.assertNotIn("action_confirmation", {block["type"] for block in completed["blocks"]})
        self.assertIn("success", {block["type"] for block in completed["blocks"]})

    def test_local_planner_creates_and_edits_task_for_named_staff(self):
        proposed = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Create task Call Vinitha for Staff priority is high due tomorrow"},
            headers=self.admin_headers,
        )
        self.assertEqual(proposed.status_code, 200)
        action = AIActionLog.query.one()
        changes = json.loads(action.payload)
        self.assertEqual(changes["title"], "Call Vinitha")
        self.assertEqual(changes["assigned_to"], self.staff.id)
        self.assertEqual(changes["priority"], "High")
        confirmed = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.admin_headers)
        self.assertEqual(confirmed.status_code, 200, confirmed.get_json())
        task = Task.query.filter_by(title="Call Vinitha", tenant_id=1).one()
        self.assertEqual(task.assigned_to, self.staff.id)

        edited = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": f"Update task id {task.id} priority to low status to in_progress"},
            headers=self.admin_headers,
        )
        self.assertEqual(edited.status_code, 200)
        edit_action = AIActionLog.query.filter_by(tool="task_update", target_id=task.id).one()
        self.assertEqual(self.client.post(f"/api/ai-chat/actions/{edit_action.id}/confirm", headers=self.admin_headers).status_code, 200)
        self.assertEqual(db.session.get(Task, task.id).priority, "Low")
        self.assertEqual(db.session.get(Task, task.id).status, "in_progress")

        deleted = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": f"Delete task id {task.id}"},
            headers=self.admin_headers,
        )
        self.assertEqual(deleted.status_code, 200, deleted.get_json())
        delete_action = AIActionLog.query.filter_by(tool="task_delete", target_id=task.id).one()
        confirmed_delete = self.client.post(
            f"/api/ai-chat/actions/{delete_action.id}/confirm", headers=self.admin_headers,
        )
        self.assertEqual(confirmed_delete.status_code, 200, confirmed_delete.get_json())
        self.assertIsNone(db.session.get(Task, task.id))

    def test_local_planner_creates_and_disables_workflow(self):
        proposed = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Create workflow Qualified lead assignment when lead status changes to qualified assign to Staff"},
            headers=self.admin_headers,
        )
        self.assertEqual(proposed.status_code, 200)
        action = AIActionLog.query.one()
        self.assertEqual(action.tool, "workflow_create")
        self.assertEqual(self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.admin_headers).status_code, 200)
        workflow = WorkflowRule.query.filter_by(name="Qualified lead assignment", tenant_id=1).one()
        self.assertTrue(workflow.is_active)

        disabled = self.client.post(
            "/api/ai-chat/ask", json={"prompt": "Disable workflow Qualified lead assignment"}, headers=self.admin_headers,
        )
        self.assertEqual(disabled.status_code, 200)
        disable_action = AIActionLog.query.filter_by(tool="workflow_disable", target_id=workflow.id).one()
        self.assertEqual(self.client.post(f"/api/ai-chat/actions/{disable_action.id}/confirm", headers=self.admin_headers).status_code, 200)
        self.assertFalse(db.session.get(WorkflowRule, workflow.id).is_active)

        edited = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Update workflow Qualified lead assignment description to Assign qualified leads"},
            headers=self.admin_headers,
        )
        self.assertEqual(edited.status_code, 200, edited.get_json())
        edit_action = AIActionLog.query.filter_by(tool="workflow_update", target_id=workflow.id).one()
        self.assertEqual(self.client.post(f"/api/ai-chat/actions/{edit_action.id}/confirm", headers=self.admin_headers).status_code, 200)
        self.assertEqual(db.session.get(WorkflowRule, workflow.id).description, "Assign qualified leads")

        deleted = self.client.post(
            "/api/ai-chat/ask",
            json={"prompt": "Delete workflow Qualified lead assignment"},
            headers=self.admin_headers,
        )
        self.assertEqual(deleted.status_code, 200, deleted.get_json())
        delete_action = AIActionLog.query.filter_by(tool="workflow_delete", target_id=workflow.id).one()
        self.assertEqual(self.client.post(f"/api/ai-chat/actions/{delete_action.id}/confirm", headers=self.admin_headers).status_code, 200)
        self.assertIsNone(db.session.get(WorkflowRule, workflow.id))

    def test_staff_cannot_mutate_another_users_workflow(self):
        other = User(name="Other Staff", email="other-workflow@example.com", role="staff", is_active=1, tenant_id=1)
        other.set_password("Staff@1234")
        db.session.add(other)
        db.session.add(RolePermission(tenant_id=1, role="staff", page_key="workflows", action="manage", allowed=1))
        db.session.flush()
        workflow = WorkflowRule(
            tenant_id=1, created_by=other.id, name="Private workflow",
            entity_type="lead", trigger_type="status_changed", actions="[]", is_active=1,
        )
        db.session.add(workflow)
        db.session.commit()
        action = self.make_pending_action(
            "workflow_delete", "workflow", workflow.id, {}, self.staff.id,
        )

        response = self.client.post(
            f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIsNotNone(db.session.get(WorkflowRule, workflow.id))
        self.assertEqual(db.session.get(AIActionLog, action.id).status, "failed")

    # --- confirm / cancel ---------------------------------------------------

    def test_confirm_executes_the_task_update_and_marks_the_action_executed(self):
        action = self.make_pending_action("task_update", "task", self.task.id, {"priority": "High"}, self.staff.id)

        response = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(db.session.get(Task, self.task.id).priority, "High")
        refreshed = db.session.get(AIActionLog, action.id)
        self.assertEqual(refreshed.status, "executed")
        self.assertIsNotNone(refreshed.executed_at)
        self.assertEqual(refreshed.to_dict()["before"]["priority"], "Medium")
        self.assertEqual(refreshed.to_dict()["after"]["priority"], "High")

    def test_confirm_is_denied_when_permission_was_revoked_after_proposal(self):
        action = self.make_pending_action("task_update", "task", self.task.id, {"priority": "High"}, self.staff.id)
        db.session.add(RolePermission(tenant_id=1, role="staff", page_key="tasks", action="update", allowed=0))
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

    def test_expired_action_cannot_execute(self):
        action = self.make_pending_action("task_update", "task", self.task.id, {"priority": "High"}, self.staff.id)
        action.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()

        response = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.staff_headers)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(db.session.get(AIActionLog, action.id).status, "expired")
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

    def test_confirm_refuses_self_deactivation_with_numeric_zero(self):
        action = self.make_pending_action(
            "employee_update", "employee", self.admin.id,
            {"is_active": 0}, self.admin.id,
        )

        response = self.client.post(
            f"/api/ai-chat/actions/{action.id}/confirm",
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(db.session.get(User, self.admin.id).is_active, 1)
        self.assertEqual(db.session.get(AIActionLog, action.id).status, "failed")

    def test_welcome_and_capabilities_are_personalized_and_permission_filtered(self):
        welcome = self.client.get("/api/ai-chat/welcome", headers=self.staff_headers)
        capabilities = self.client.get("/api/ai-chat/capabilities", headers=self.staff_headers)

        self.assertEqual(welcome.status_code, 200)
        self.assertIn("Staff", welcome.get_json()["greeting"])
        self.assertEqual(welcome.get_json()["permission_scope"], "Records assigned to you")
        tool_names = {row["name"] for row in capabilities.get_json()["tools"]}
        self.assertIn("task_create", tool_names)
        self.assertNotIn("employee_deactivate", tool_names)
        self.assertFalse(capabilities.get_json()["auto_execute_safe_writes"])

    def test_confirm_never_crosses_tenant_boundary(self):
        db.session.add(Tenant(
            id=2, name="Other Tenant", slug="other-tenant", status="active",
            plan_code="premium", subscription_status="active",
        ))
        db.session.flush()
        outsider = User(name="Other", email="other-tenant@example.com", role="staff", is_active=1, tenant_id=2)
        outsider.set_password("Staff@1234")
        db.session.add(outsider)
        db.session.flush()
        other_task = Task(title="Private task", assigned_to=outsider.id, created_by=outsider.id, tenant_id=2)
        db.session.add(other_task)
        db.session.commit()
        action = self.make_pending_action("task_update", "task", other_task.id, {"priority": "High"}, self.admin.id)

        response = self.client.post(f"/api/ai-chat/actions/{action.id}/confirm", headers=self.admin_headers)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(db.session.get(Task, other_task.id).priority, "Medium")
        self.assertEqual(db.session.get(AIActionLog, action.id).status, "failed")

    def test_staff_action_list_is_private_but_admin_can_audit_tenant(self):
        self.make_pending_action("task_update", "task", self.task.id, {"priority": "High"}, self.staff.id)
        self.make_pending_action("lead_update", "lead", self.lead.id, {"tag": "hot"}, self.admin.id)

        staff_rows = self.client.get("/api/ai-chat/actions", headers=self.staff_headers).get_json()
        admin_rows = self.client.get("/api/ai-chat/actions", headers=self.admin_headers).get_json()

        self.assertEqual(len(staff_rows), 1)
        self.assertEqual(staff_rows[0]["requested_by"], self.staff.id)
        self.assertEqual(len(admin_rows), 2)
        self.assertEqual(self.client.get("/api/ai-chat/actions/summary", headers=self.staff_headers).status_code, 403)
        summary = self.client.get("/api/ai-chat/actions/summary", headers=self.admin_headers).get_json()
        self.assertEqual(summary["counts"]["today"], 2)
        self.assertEqual(len(summary["items"]), 2)


if __name__ == "__main__":
    unittest.main()
