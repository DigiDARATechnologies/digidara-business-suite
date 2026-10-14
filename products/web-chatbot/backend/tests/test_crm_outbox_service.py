import hashlib
import hmac
import json
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# crm.example.com is not a real resolvable host -- these tests exercise
# deliver_pending's happy/retry paths, which now run every endpoint through
# crm_credentials_service.validate_safe_https_endpoint (a real DNS lookup +
# private-IP rejection, ported from Voice AI's SSRF guard). Tests that need
# delivery to actually reach the httpx.post call mock socket.getaddrinfo to
# resolve to a safe public IP, the same way Voice AI's own
# test_tenant_credentials_service.py does for this exact validator.
_SAFE_PUBLIC_ADDRINFO = [(2, 1, 6, "", ("8.8.8.8", 443))]

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


from fastapi import HTTPException

import crm_outbox_service
from database import Base
from fakes import LEAD_FIELDS
from models import Agent, Conversation, CrmOutboxEvent, Lead, Tenant
from routers.leads import capture_lead, sync_crm_now
from schemas import LeadCaptureRequest

API_KEY = "crm-api-key-123"
SIGNING_SECRET = "crm-signing-secret-456"


class CrmOutboxServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant = Tenant(name="Acme Co")
        self.db.add(self.tenant)
        self.db.flush()
        self.agent = Agent(tenant_id=self.tenant.id, name="Support Bot", channel="website", tone="friendly", lead_capture_fields=LEAD_FIELDS)
        self.db.add(self.agent)
        self.db.flush()
        self.conversation = Conversation(
            tenant_id=self.tenant.id, agent_id=self.agent.id, channel="website", visitor_id="visitor-1"
        )
        self.db.add(self.conversation)
        self.db.flush()

    def tearDown(self):
        self.db.close()

    def _lead(self, **overrides):
        defaults = dict(
            tenant_id=self.tenant.id,
            conversation_id=self.conversation.id,
            channel="website",
            stage="New",
            name="Priya",
            email="priya@example.com",
            phone="919876543210",
            custom_fields={"budget": "$500/mo", "company": "Acme"},
        )
        defaults.update(overrides)
        lead = Lead(**defaults)
        self.db.add(lead)
        self.db.commit()
        return lead


    def _channel_lead(self, channel, tenant=None, phone="+919876543210"):
        import uuid
        tenant=tenant or self.tenant
        agent_channel = "website" if channel in ("widget", "chatbot") else channel
        agent=self.db.scalar(select(Agent).where(Agent.tenant_id==tenant.id,Agent.channel==agent_channel))
        if agent is None:
            agent=Agent(tenant_id=tenant.id,name="Channel agent",channel=agent_channel,tone="friendly")
            self.db.add(agent);self.db.flush()
        conversation=Conversation(tenant_id=tenant.id,agent_id=agent.id,channel=channel,visitor_id=uuid.uuid4().hex)
        self.db.add(conversation);self.db.flush()
        lead=Lead(tenant_id=tenant.id,conversation_id=conversation.id,channel=channel,name="Test Lead",phone=phone)
        self.db.add(lead);self.db.commit()
        return lead

    @patch.dict(os.environ,{"CRM_INTEGRATION_URL":"https://crm.example.com/api/integrations/leads","CRM_INTEGRATION_API_KEY":API_KEY,"CRM_INTEGRATION_SIGNING_SECRET":SIGNING_SECRET})
    def test_four_channel_syncs_only_deliver_their_own_tenant_and_channel(self):
        channels=["website","widget","chatbot","whatsapp","instagram","messenger"]
        for channel in channels:
            crm_outbox_service.enqueue_lead(self.db,self.tenant,self._channel_lead(channel))
        other=Tenant(name="Other workspace");self.db.add(other);self.db.commit()
        other_lead=self._channel_lead("whatsapp",other)
        crm_outbox_service.enqueue_lead(self.db,other,other_lead)
        with patch("crm_credentials_service.socket.getaddrinfo",return_value=_SAFE_PUBLIC_ADDRINFO),patch("crm_outbox_service.httpx.post") as post:
            post.return_value=MagicMock(status_code=201)
            post.return_value.json.side_effect=lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            for channel,allowed in crm_outbox_service.SYNC_CHANNELS.items():
                with self.subTest(channel=channel):
                    post.reset_mock()
                    result=crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel=channel)
                    self.assertEqual(result["delivered"],len(allowed))
                    self.assertEqual(result["remaining"],0)
                    payloads=[json.loads(call.kwargs["content"]) for call in post.call_args_list]
                    self.assertEqual({p["channel"] for p in payloads},set(allowed))
                    self.assertEqual({p["tenant_id"] for p in payloads},{self.tenant.id})
        event=self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==other_lead.id))
        self.assertEqual(event.status,"pending")

    @patch.dict(os.environ,{"CRM_INTEGRATION_URL":"https://crm.example.com/api/integrations/leads","CRM_INTEGRATION_API_KEY":API_KEY,"CRM_INTEGRATION_SIGNING_SECRET":SIGNING_SECRET})
    def test_manual_channel_sync_recovers_unqueued_leads_and_reports_missing_phone(self):
        good=self._channel_lead("instagram")
        missing=self._channel_lead("instagram",phone=None)
        other_channel=self._channel_lead("messenger")
        rejected=self._channel_lead("instagram")
        crm_outbox_service.enqueue_lead(self.db,self.tenant,rejected)
        event=self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==rejected.id))
        event.status="rejected";event.last_error="Course field required";self.db.commit()
        with patch("crm_credentials_service.socket.getaddrinfo",return_value=_SAFE_PUBLIC_ADDRINFO),patch("crm_outbox_service.httpx.post") as post:
            post.return_value=MagicMock(status_code=201)
            post.return_value.json.side_effect=lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            result=crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel="instagram")
        self.assertEqual(result["delivered"],1)
        self.assertEqual(result["missing_phone"],1)
        self.assertEqual(result["remaining"],0)
        self.assertEqual(post.call_count,1)
        self.assertEqual(json.loads(post.call_args.kwargs["content"])["external_id"],f"chatbot:lead:{good.id}")
        self.db.refresh(event);self.assertEqual(event.status,"rejected")
        self.assertEqual(event.last_error,"Course field required")
        self.assertIsNone(self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==missing.id)))
        self.assertIsNone(self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==other_channel.id)))


    @patch.dict(os.environ,{"CRM_INTEGRATION_URL":"https://crm.example.com/api/integrations/leads","CRM_INTEGRATION_API_KEY":API_KEY,"CRM_INTEGRATION_SIGNING_SECRET":SIGNING_SECRET})
    def test_legacy_outbox_payload_without_channel_is_filtered_without_rewriting(self):
        lead=self._channel_lead("whatsapp")
        crm_outbox_service.enqueue_lead(self.db,self.tenant,lead)
        event=self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==lead.id))
        payload=json.loads(event.payload_json);payload.pop("channel")
        event.payload_json=json.dumps(payload);self.db.commit()
        original=event.payload_json
        with patch("crm_credentials_service.socket.getaddrinfo",return_value=_SAFE_PUBLIC_ADDRINFO),patch("crm_outbox_service.httpx.post") as post:
            post.return_value=MagicMock(status_code=201)
            post.return_value.json.return_value={"results":[{"event_id":event.event_key,"status":"accepted"}]}
            self.assertEqual(crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel="instagram")["delivered"],0)
            post.assert_not_called()
            self.assertEqual(crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel="whatsapp")["delivered"],1)
        self.assertEqual(post.call_args.kwargs["content"],original.encode())
        self.db.refresh(event);self.assertEqual(event.payload_json,original)

    def test_phone_correction_queues_each_social_channel_without_auto_delivery(self):
        from types import SimpleNamespace
        from routers.leads import update_lead
        from schemas import LeadUpdate
        for channel in ("instagram","messenger"):
            with self.subTest(channel=channel):
                lead=self._channel_lead(channel,phone=None)
                with patch("crm_outbox_service.httpx.post") as post:
                    update_lead(lead.id,LeadUpdate(phone="+919876543210"),self.db,SimpleNamespace(tenant_id=self.tenant.id))
                post.assert_not_called()
                event=self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==lead.id))
                self.assertEqual(event.status,"pending")
                self.assertEqual(json.loads(event.payload_json)["channel"],channel)

    def test_channel_jobs_deduplicate_per_channel_and_forward_the_filter(self):
        import crm_sync_job_service as jobs
        from models import CrmSyncJob
        self.db.commit()
        with patch("crm_sync_job_service.Thread") as thread:
            first=jobs.start_job(self.db,self.tenant.id,channel="whatsapp")
            second=jobs.start_job(self.db,self.tenant.id,channel="whatsapp")
            third=jobs.start_job(self.db,self.tenant.id,channel="instagram")
        self.assertEqual(first["job_id"],second["job_id"])
        self.assertNotEqual(first["job_id"],third["job_id"])
        self.assertEqual(thread.call_count,2)
        self.assertEqual(first["channel"],"whatsapp")
        with patch("crm_sync_job_service.SessionLocal",side_effect=lambda: Session(self.engine)),patch("crm_sync_job_service.sync_tenant",return_value={"delivered":1,"remaining":0}) as sync:
            jobs.run_job(first["job_id"])
        self.assertEqual(sync.call_args.kwargs["channel"],"whatsapp")
        self.db.expire_all()
        self.assertEqual(self.db.get(CrmSyncJob,third["job_id"]).status,"queued")

    def test_invalid_sync_channel_is_rejected_before_enqueue_or_delivery(self):
        import crm_sync_job_service as jobs
        from pydantic import ValidationError
        from routers.leads import SyncTriggerRequest
        with self.assertRaises(ValidationError):
            SyncTriggerRequest(tenant_id=self.tenant.id,channel="email")
        with self.assertRaises(ValueError),patch("crm_sync_job_service.Thread") as thread:
            jobs.start_job(self.db,self.tenant.id,channel="email")
        thread.assert_not_called()
        with self.assertRaises(ValueError):
            crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel="email")


    def _scored_lead(self, channel="instagram", score=None, chatted=True, phone="+919876543210"):
        from models import Message
        lead=self._channel_lead(channel,phone=phone)
        lead.lead_score=score
        if chatted:
            self.db.add(Message(tenant_id=lead.tenant_id,conversation_id=lead.conversation_id,sender="visitor",text="Hello"))
        self.db.commit()
        return lead

    def test_preview_counts_are_disjoint_channel_scoped_and_read_only(self):
        from models import Message, CrmSyncJob
        for score in ("Hot","Warm","Cold",None):
            self._scored_lead(score=score)
        self._scored_lead(score="Hot",chatted=False)
        self._scored_lead(phone=None)
        self._scored_lead(channel="messenger",score="Hot")
        other=Tenant(name="Other tenant");self.db.add(other);self.db.commit()
        foreign=self._channel_lead("instagram",other)
        foreign.lead_score="Hot"
        self.db.add(Message(tenant_id=other.id,conversation_id=foreign.conversation_id,sender="visitor",text="Hi"));self.db.commit()
        with patch("crm_sync_job_service.Thread") as thread,patch("crm_outbox_service.httpx.post") as post:
            counts=crm_outbox_service.channel_summary(self.db,self.tenant.id,"instagram")
        self.assertEqual(counts,{"hot":1,"warm":1,"cold":1,"unrated":1,"not_chatted":1,"total":5,"missing_phone":1})
        self.assertEqual(len(list(self.db.scalars(select(CrmOutboxEvent)))),0)
        self.assertEqual(len(list(self.db.scalars(select(CrmSyncJob)))),0)
        thread.assert_not_called();post.assert_not_called()

    @patch.dict(os.environ,{"CRM_INTEGRATION_URL":"https://crm.example.com/api/integrations/leads","CRM_INTEGRATION_API_KEY":API_KEY,"CRM_INTEGRATION_SIGNING_SECRET":SIGNING_SECRET})
    def test_selected_hot_only_sends_hot_and_does_not_enqueue_unselected_groups(self):
        hot=self._scored_lead(score="Hot")
        warm=self._scored_lead(score="Warm")
        cold=self._scored_lead(score="Cold")
        unrated=self._scored_lead()
        no_chat=self._scored_lead(chatted=False)
        crm_outbox_service.enqueue_lead(self.db,self.tenant,warm)
        with patch("crm_credentials_service.socket.getaddrinfo",return_value=_SAFE_PUBLIC_ADDRINFO),patch("crm_outbox_service.httpx.post") as post:
            post.return_value=MagicMock(status_code=201)
            post.return_value.json.side_effect=lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            result=crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel="instagram",tiers=["hot"])
        self.assertEqual(result["delivered"],1)
        self.assertEqual(result["remaining"],1)
        self.assertEqual(result["remaining_selected"],0)
        self.assertEqual(json.loads(post.call_args.kwargs["content"])["external_id"],f"chatbot:lead:{hot.id}")
        for lead in (cold,unrated,no_chat):
            self.assertIsNone(self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==lead.id)))
        self.assertEqual(self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==warm.id)).status,"pending")

    @patch.dict(os.environ,{"CRM_INTEGRATION_URL":"https://crm.example.com/api/integrations/leads","CRM_INTEGRATION_API_KEY":API_KEY,"CRM_INTEGRATION_SIGNING_SECRET":SIGNING_SECRET})
    def test_no_conversation_is_opt_in_and_not_part_of_unrated(self):
        chatted=self._scored_lead()
        no_chat=self._scored_lead(chatted=False)
        with patch("crm_credentials_service.socket.getaddrinfo",return_value=_SAFE_PUBLIC_ADDRINFO),patch("crm_outbox_service.httpx.post") as post:
            post.return_value=MagicMock(status_code=201)
            post.return_value.json.side_effect=lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            first=crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel="instagram",tiers=["unrated"])
            self.assertEqual(first["delivered"],1)
            self.assertEqual(json.loads(post.call_args.kwargs["content"])["external_id"],f"chatbot:lead:{chatted.id}")
            self.assertIsNone(self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==no_chat.id)))
            second=crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel="instagram",tiers=["not_chatted"])
            self.assertEqual(second["delivered"],1)
            self.assertEqual(json.loads(post.call_args.kwargs["content"])["external_id"],f"chatbot:lead:{no_chat.id}")

    def test_preview_excludes_terminal_deferred_and_claimed_events(self):
        from datetime import datetime,timedelta,timezone
        for status in ("delivered","rejected","gave_up","failed","pending"):
            lead=self._scored_lead(score="Hot")
            crm_outbox_service.enqueue_lead(self.db,self.tenant,lead)
            event=self.db.scalar(select(CrmOutboxEvent).where(CrmOutboxEvent.lead_id==lead.id))
            event.status=status
            if status=="failed": event.next_attempt_at=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(hours=1)
            if status=="pending":
                event.claim_token="claimed";event.claim_until=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(hours=1)
            self.db.commit()
        self.assertEqual(crm_outbox_service.channel_summary(self.db,self.tenant.id,"instagram")["total"],0)

    def test_active_job_requires_identical_normalized_selection(self):
        import crm_sync_job_service as jobs
        from models import CrmSyncJob
        self.db.commit()
        with patch("crm_sync_job_service.Thread") as thread:
            first=jobs.start_job(self.db,self.tenant.id,channel="instagram",tiers=["warm","hot"])
            repeated=jobs.start_job(self.db,self.tenant.id,channel="instagram",tiers=["hot","warm","hot"])
            with self.assertRaises(jobs.ActiveSelectionConflict):
                jobs.start_job(self.db,self.tenant.id,channel="instagram",tiers=["cold"])
        self.assertEqual(first["job_id"],repeated["job_id"])
        self.assertEqual(first["tiers"],["hot","warm"])
        thread.assert_called_once()
        with patch("crm_sync_job_service.SessionLocal",side_effect=lambda: Session(self.engine)),patch("crm_sync_job_service.sync_tenant",return_value={"delivered":0}) as sync:
            jobs.run_job(first["job_id"])
        self.assertEqual(sync.call_args.kwargs["tiers"],["hot","warm"])
        self.assertEqual(json.loads(self.db.get(CrmSyncJob,first["job_id"]).tiers_json),["hot","warm"])

    def test_empty_invalid_and_call_only_groups_cannot_fall_back_to_all(self):
        from pydantic import ValidationError
        from routers.leads import SyncTriggerRequest
        for tiers in ([],["not_called"],["bogus"],"hot",[None]):
            with self.subTest(tiers=tiers),self.assertRaises(ValidationError):
                SyncTriggerRequest(tenant_id=self.tenant.id,channel="instagram",tiers=tiers)
        with self.assertRaises(ValueError):
            crm_outbox_service.sync_tenant(self.db,self.tenant.id,channel="instagram",tiers=[])

    def test_sync_continues_after_empty_batch_without_time_cutoff(self):
        for i in range(45):
            conversation = Conversation(tenant_id=self.tenant.id, agent_id=self.agent.id, channel="website", visitor_id=f"visitor-{i+2}")
            self.db.add(conversation)
            self.db.flush()
            lead = self._lead(email=f"lead{i}@example.com", conversation_id=conversation.id)
            crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
        with patch("crm_outbox_service.deliver_pending", return_value=0) as deliver:
            result = crm_outbox_service.sync_tenant(self.db, self.tenant.id)
        self.assertEqual(deliver.call_count, 3)
        batches = [call.kwargs["event_ids"] for call in deliver.call_args_list]
        self.assertEqual([len(batch) for batch in batches], [20,20,5])
        self.assertEqual(len(set(sum(batches, []))), 45)
        self.assertTrue(all("deadline" not in call.kwargs for call in deliver.call_args_list))
        self.assertEqual(result["remaining"],45)
        progress=MagicMock()
        with patch("crm_outbox_service.deliver_pending",side_effect=[20,20,5]):
            self.assertEqual(crm_outbox_service.sync_tenant(self.db,self.tenant.id,progress=progress)["delivered"],45)
        self.assertEqual(progress.call_args.args[0]["processed"],45)
        self.assertEqual(progress.call_args.args[0]["total"],45)

        import crm_sync_job_service as jobs
        from models import CrmSyncJob
        with patch.dict(os.environ,{"CRM_INTEGRATION_URL":"https://crm.example.com/api/integrations/leads","CRM_INTEGRATION_API_KEY":API_KEY,"CRM_INTEGRATION_SIGNING_SECRET":SIGNING_SECRET}), patch("crm_credentials_service.socket.getaddrinfo",return_value=_SAFE_PUBLIC_ADDRINFO),patch("crm_outbox_service.httpx.post") as post,patch("crm_sync_job_service.SessionLocal",side_effect=lambda: Session(self.engine)),patch("crm_sync_job_service.Thread"):
            post.return_value=MagicMock(status_code=201)
            post.return_value.json.side_effect=lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            job=jobs.start_job(self.db,self.tenant.id)
            jobs.run_job(job["job_id"])
            self.db.expire_all()
            result=jobs.job_result(self.db.get(CrmSyncJob,job["job_id"]))
        self.assertEqual(result["status"],"completed")
        self.assertEqual(result["delivered"],45)
        self.assertEqual(result["remaining"],0)
        self.assertEqual(post.call_count,45)


    def test_background_sync_reuses_active_job_and_stores_result(self):
        import crm_sync_job_service as jobs
        from models import CrmSyncJob
        self.db.commit()
        with patch("crm_sync_job_service.Thread") as thread:
            first = jobs.start_job(self.db,self.tenant.id)
            second = jobs.start_job(self.db,self.tenant.id)
        self.assertEqual(first["job_id"],second["job_id"])
        self.assertEqual(first["status"],"queued")
        thread.assert_called_once()
        expected = {"delivered":45,"remaining":0,"accepted":45}
        with patch("crm_sync_job_service.SessionLocal",side_effect=lambda: Session(self.engine)), patch("crm_sync_job_service.sync_tenant",return_value=expected):
            jobs.run_job(first["job_id"])
        self.db.expire_all()
        job = self.db.get(CrmSyncJob,first["job_id"])
        self.assertEqual(jobs.job_result(job)["delivered"],45)
        self.assertEqual(job.status,"completed")
        self.assertIsNone(job.active_tenant)

    def test_restart_marks_job_interrupted_without_automatic_delivery(self):
        import crm_sync_job_service as jobs
        from models import CrmSyncJob
        self.db.commit()
        with patch("crm_sync_job_service.Thread"):
            result=jobs.start_job(self.db,self.tenant.id)
        with patch("crm_sync_job_service.SessionLocal",side_effect=lambda: Session(self.engine)),patch("crm_sync_job_service.sync_tenant") as sync:
            jobs.recover_jobs()
        sync.assert_not_called()
        self.db.expire_all()
        job=self.db.get(CrmSyncJob,result["job_id"])
        self.assertEqual(job.status,"failed")
        self.assertIsNone(job.active_tenant)

    def test_job_status_is_scoped_to_authenticated_source_tenant(self):
        from models import CrmSyncJob
        from routers.leads import sync_crm_status
        job=CrmSyncJob(tenant_id=self.tenant.id,status="completed",result_json="{}")
        other=Tenant(name="Other workspace")
        self.db.add_all([job,other]);self.db.commit()
        with patch.dict(os.environ,{"CRM_SYNC_TRIGGER_API_KEY":"job-test-key"}):
            with self.assertRaises(HTTPException) as error:
                sync_crm_status(job.id,other.id,"job-test-key",self.db)
            self.assertEqual(error.exception.status_code,404)
            self.assertEqual(sync_crm_status(job.id,self.tenant.id,"job-test-key",self.db)["status"],"completed")

    def test_enqueue_creates_a_pending_event_with_the_crm_contract_fields(self):
        lead = self._lead()
        event_id = crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
        self.assertIsNotNone(event_id)

        event = self.db.get(CrmOutboxEvent, event_id)
        self.assertEqual("pending", event.status)
        self.assertEqual(f"chatbot.lead.captured:{lead.id}", event.event_key)
        self.assertEqual(f"chatbot:lead:{lead.id}", event.external_id)

        payload = json.loads(event.payload_json)
        self.assertEqual("chatbot", payload["source_system"])
        self.assertEqual("chatbot", payload["source"])
        self.assertEqual("Priya", payload["name"])
        self.assertEqual("919876543210", payload["phone"])
        self.assertEqual("priya@example.com", payload["email"])
        self.assertIn("budget: $500/mo", payload["notes"])
        # Deliberately never sends lead_category -- see module docstring.
        self.assertNotIn("lead_category", payload)

    def test_notes_omit_fields_that_duplicate_name_email_phone(self):
        lead = self._lead(custom_fields={"name": "Priya", "email": "priya@example.com", "phone": "919876543210", "budget": "$500/mo"})
        crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
        event = self.db.scalar(select(CrmOutboxEvent))
        notes = json.loads(event.payload_json)["notes"]
        self.assertEqual("budget: $500/mo", notes)

    def test_enqueue_is_idempotent_for_the_same_lead(self):
        lead = self._lead()
        first = crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
        second = crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
        self.assertEqual(first, second)
        self.assertEqual(1, len(list(self.db.scalars(select(CrmOutboxEvent)))))

    def test_migrated_chatbot_and_whatsapp_preserve_nested_history_on_enqueue(self):
        import copy
        history = {"source_id": 86, "source_table": "chat_users", "opportunity_conflict": True,
                   "old_crm_records": [{"id": 9, "status": "won", "notes": "Original note — keep",
                                        "assigned_to": 3}, {"id": 216, "status": "new"}],
                   "message_clock_times": ["10:01", "10:02"]}
        for channel in ("website", "whatsapp"):
            with self.subTest(channel=channel):
                lead = self._channel_lead(channel)
                lead.custom_fields = {"legacy_migration": copy.deepcopy(history)}
                self.db.commit()
                event_id = crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
                self.db.flush()
                payload = json.loads(self.db.get(CrmOutboxEvent, event_id).payload_json)
                self.assertEqual(channel, payload["channel"])
                prefix = "Legacy CRM migration history: "
                self.assertTrue(payload["notes"].startswith(prefix))
                self.assertEqual(history, json.loads(payload["notes"][len(prefix):]))
                self.assertEqual(history, lead.custom_fields["legacy_migration"])
                self.assertEqual(event_id, crm_outbox_service.enqueue_lead(self.db, self.tenant, lead))

    def test_structured_custom_answers_and_false_zero_are_not_lost(self):
        lead = self._lead(custom_fields={"choices": ["A", {"value": "B"}], "details": {"empty": None},
                                         "count": 0, "consent": False, "blank": " ", "missing": None})
        notes = crm_outbox_service._build_notes(lead)
        self.assertIn('"value": "B"', notes)
        self.assertIn('"empty": null', notes)
        self.assertIn("count: 0", notes)
        self.assertIn("consent: False", notes)
        self.assertNotIn("blank:", notes)
        self.assertNotIn("missing:", notes)

    def test_historical_enquiry_fields_promoted_without_lifecycle_or_owner(self):
        for channel in ("website", "whatsapp"):
            with self.subTest(channel=channel):
                lead = self._channel_lead(channel)
                old = {"course_name": "Python", "lead_category": "course", "service": "Python enquiry",
                       "status": "won", "assigned_to": 99}
                lead.custom_fields = {"legacy_migration": {"migration":"old-crm-20261014", "old_crm_records": [old]}}
                payload = crm_outbox_service._build_payload(self.tenant, lead)
                self.assertEqual("Python", payload["course_name"])
                self.assertEqual("historical_import", payload["lead_form_key"])
                self.assertEqual("Python enquiry", payload["service"])
                self.assertNotIn("status", payload)
                self.assertNotIn("assigned_to", payload)
                lead.custom_fields = {"legacy_migration": {"old_crm_records": [old, dict(old, course_name="Other")]}}
                self.assertNotIn("course_name", crm_outbox_service._build_payload(self.tenant, lead))

    def test_lead_without_a_phone_is_not_enqueued(self):
        lead = self._lead(phone=None)
        event_id = crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
        self.assertIsNone(event_id)
        self.assertEqual(0, len(list(self.db.scalars(select(CrmOutboxEvent)))))

    @patch.dict(os.environ, {}, clear=False)
    def test_delivery_is_a_noop_when_crm_is_not_configured(self):
        for key in ("CRM_INTEGRATION_URL", "CRM_INTEGRATION_API_KEY", "CRM_INTEGRATION_SIGNING_SECRET"):
            os.environ.pop(key, None)
        lead = self._lead()
        crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
        with patch("crm_outbox_service.httpx.post") as post:
            delivered = crm_outbox_service.deliver_pending(self.db)
        self.assertEqual(0, delivered)
        post.assert_not_called()

    @patch.dict(
        os.environ,
        {
            "CRM_INTEGRATION_URL": "https://crm.example.com/api/integrations/leads",
            "CRM_INTEGRATION_API_KEY": API_KEY,
            "CRM_INTEGRATION_SIGNING_SECRET": SIGNING_SECRET,
        },
    )
    def test_delivery_sends_crm_authentication_headers_and_marks_lead_synced(self):
        lead = self._lead()
        crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)

        with patch("crm_credentials_service.socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO), \
                patch("crm_outbox_service.httpx.post") as post:
            post.return_value = MagicMock(status_code=201)
            post.return_value.json.side_effect = lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            delivered = crm_outbox_service.deliver_pending(self.db)

        self.assertEqual(1, delivered)
        _, kwargs = post.call_args
        headers = kwargs["headers"]
        self.assertEqual(API_KEY, headers["X-CRM-API-Key"])
        timestamp = headers["X-CRM-Timestamp"]
        self.assertLessEqual(abs(int(time.time()) - int(timestamp)), 300)
        expected_sig = hmac.new(
            SIGNING_SECRET.encode(), timestamp.encode() + b"." + kwargs["content"], hashlib.sha256
        ).hexdigest()
        self.assertEqual(expected_sig, headers["X-CRM-Signature"])

        self.db.refresh(lead)
        self.assertIsNotNone(lead.crm_synced_at)
        self.assertEqual(f"chatbot:lead:{lead.id}", lead.crm_external_id)

    @patch.dict(
        os.environ,
        {
            "CRM_INTEGRATION_URL": "https://crm.example.com/api/integrations/leads",
            "CRM_INTEGRATION_API_KEY": API_KEY,
            "CRM_INTEGRATION_SIGNING_SECRET": SIGNING_SECRET,
        },
    )
    def test_failed_delivery_schedules_a_retry_and_leaves_lead_unsynced(self):
        lead = self._lead()
        crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)

        with patch("crm_credentials_service.socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO), \
                patch("crm_outbox_service.httpx.post", side_effect=Exception("connection refused")):
            delivered = crm_outbox_service.deliver_pending(self.db)

        self.assertEqual(0, delivered)
        event = self.db.scalar(select(CrmOutboxEvent))
        self.assertEqual("failed", event.status)
        self.assertEqual(1, event.attempt_count)
        self.assertIn("Delivery error: Exception", event.last_error)
        self.assertIsNotNone(event.next_attempt_at)

        self.db.refresh(lead)
        self.assertIsNone(lead.crm_synced_at)

    @patch.dict(
        os.environ,
        {
            "CRM_INTEGRATION_URL": "http://crm.example.com/api/integrations/leads",  # not https
            "CRM_INTEGRATION_API_KEY": API_KEY,
            "CRM_INTEGRATION_SIGNING_SECRET": SIGNING_SECRET,
        },
    )
    def test_non_https_endpoint_is_never_requested(self):
        lead = self._lead()
        crm_outbox_service.enqueue_lead(self.db, self.tenant, lead)
        with patch("crm_outbox_service.httpx.post") as post:
            delivered = crm_outbox_service.deliver_pending(self.db)
        self.assertEqual(0, delivered)
        post.assert_not_called()

    def test_enqueue_rejects_a_lead_tenant_mismatch(self):
        """Defense in depth: enqueue_lead must never write an outbox event
        for a lead that doesn't actually belong to the given tenant."""
        other_tenant = Tenant(name="Other Co")
        self.db.add(other_tenant)
        self.db.commit()
        lead = self._lead()  # belongs to self.tenant
        with self.assertRaises(ValueError):
            crm_outbox_service.enqueue_lead(self.db, other_tenant, lead)
        self.assertEqual(0, len(list(self.db.scalars(select(CrmOutboxEvent)))))

    @patch("crm_credentials_service.socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO)
    def test_two_tenants_with_their_own_crm_credentials_are_delivered_to_their_own_endpoint(self, _dns):
        """Per-event credential resolution: two tenants due for delivery in
        the same call, each with their own stored CRM credentials, must
        each be sent to their own endpoint -- never to each other's."""
        import crm_credentials_service

        other_tenant = Tenant(name="Other Co")
        self.db.add(other_tenant)
        self.db.flush()
        other_agent = Agent(tenant_id=other_tenant.id, name="Other Bot", channel="website", tone="friendly", lead_capture_fields=LEAD_FIELDS)
        self.db.add(other_agent)
        self.db.flush()
        other_conversation = Conversation(
            tenant_id=other_tenant.id, agent_id=other_agent.id, channel="website", visitor_id="visitor-2"
        )
        self.db.add(other_conversation)
        self.db.commit()

        crm_credentials_service.set_crm_credential(
            self.db, self.tenant.id,
            endpoint="https://a.example.com/webhook", api_key="a-key", signing_secret="a-secret",
        )
        crm_credentials_service.set_crm_credential(
            self.db, other_tenant.id,
            endpoint="https://b.example.com/webhook", api_key="b-key", signing_secret="b-secret",
        )

        lead_a = self._lead()
        lead_b = self._lead(tenant_id=other_tenant.id, conversation_id=other_conversation.id, phone="919000000009")
        crm_outbox_service.enqueue_lead(self.db, self.tenant, lead_a)
        crm_outbox_service.enqueue_lead(self.db, other_tenant, lead_b)

        with patch("crm_outbox_service.httpx.post", return_value=MagicMock(status_code=201)) as post:
            post.return_value.json.side_effect = lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            delivered = crm_outbox_service.deliver_pending(self.db)

        self.assertEqual(2, delivered)
        called_urls = {call.args[0] for call in post.call_args_list}
        called_keys = {call.kwargs["headers"]["X-CRM-API-Key"] for call in post.call_args_list}
        self.assertEqual({"https://a.example.com/webhook", "https://b.example.com/webhook"}, called_urls)
        self.assertEqual({"a-key", "b-key"}, called_keys)

    @patch.dict(os.environ,{"CRM_INTEGRATION_URL":"https://crm.example.com/api/integrations/leads","CRM_INTEGRATION_API_KEY":API_KEY,"CRM_INTEGRATION_SIGNING_SECRET":SIGNING_SECRET})
    def test_skipped_is_terminal_until_manual_requeue_and_bare_2xx_is_not_accepted(self):
        lead=self._lead();crm_outbox_service.enqueue_lead(self.db,self.tenant,lead)
        event=self.db.scalar(select(CrmOutboxEvent));response=MagicMock(status_code=422)
        response.json.return_value={"results":[{"event_id":event.event_key,"status":"skipped","reason":"Course Name is required"}]}
        with patch("crm_credentials_service.socket.getaddrinfo",return_value=_SAFE_PUBLIC_ADDRINFO),patch("crm_outbox_service.httpx.post",return_value=response) as post:
            self.assertEqual(crm_outbox_service.deliver_pending(self.db,tenant_id=self.tenant.id),0)
            self.db.refresh(event);self.assertEqual(event.status,"rejected");self.assertIsNone(event.next_attempt_at)
            self.assertIn("Course Name",event.last_error)
            crm_outbox_service.deliver_pending(self.db,tenant_id=self.tenant.id);self.assertEqual(post.call_count,1)
            event.status="pending";self.db.commit()
            response.status_code=200;response.json.return_value={}
            self.assertEqual(crm_outbox_service.deliver_pending(self.db,tenant_id=self.tenant.id),0)
            self.db.refresh(event);self.assertEqual(event.status,"failed")
            self.assertIsNone(lead.crm_synced_at)

    @patch.dict(os.environ,{"CRM_INTEGRATION_URL":"https://crm.example.com/api/integrations/leads","CRM_INTEGRATION_API_KEY":API_KEY,"CRM_INTEGRATION_SIGNING_SECRET":SIGNING_SECRET})
    def test_failures_are_bounded_and_redirects_disabled(self):
        lead=self._lead();crm_outbox_service.enqueue_lead(self.db,self.tenant,lead)
        event=self.db.scalar(select(CrmOutboxEvent));event.attempt_count=crm_outbox_service.MAX_ATTEMPTS-1;self.db.commit()
        response=MagicMock(status_code=503);response.json.return_value={"results":[{"event_id":event.event_key,"status":"failed","reason":"temporary"}]}
        with patch("crm_credentials_service.socket.getaddrinfo",return_value=_SAFE_PUBLIC_ADDRINFO),patch("crm_outbox_service.httpx.post",return_value=response) as post:
            self.assertEqual(crm_outbox_service.deliver_pending(self.db,tenant_id=self.tenant.id),0)
        self.assertFalse(post.call_args.kwargs["follow_redirects"])
        self.db.refresh(event);self.assertEqual(event.status,"gave_up");self.assertIsNone(event.next_attempt_at)

    def test_atomic_claim_and_expired_lease_fence_stale_results(self):
        from datetime import datetime,timedelta,timezone
        lead=self._lead();crm_outbox_service.enqueue_lead(self.db,self.tenant,lead)
        event=self.db.scalar(select(CrmOutboxEvent));first=crm_outbox_service._claim_event(self.db,event)
        with Session(self.engine) as other:
            other_event=other.get(CrmOutboxEvent,event.id)
            self.assertIsNone(crm_outbox_service._claim_event(other,other_event))
            event.claim_until=datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(seconds=1);self.db.commit()
            second=crm_outbox_service._claim_event(other,other_event)
            self.assertIsNotNone(second);self.assertNotEqual(first,second)
            self.assertFalse(crm_outbox_service._record_result(self.db,event,first,"accepted",None,{},None))
            self.assertTrue(crm_outbox_service._record_result(other,other_event,second,"accepted",None,{},None))


class CaptureLeadCrmWiringTests(unittest.TestCase):
    """Proves the actual endpoint wires into the outbox, not just the
    outbox functions in isolation."""

    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant = Tenant(name="Acme Co", widget_key="widget-key-1")
        self.db.add(self.tenant)
        self.db.flush()
        self.agent = Agent(tenant_id=self.tenant.id, name="Support Bot", channel="website", tone="friendly", lead_capture_fields=LEAD_FIELDS)
        self.db.add(self.agent)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch.dict(
        os.environ,
        {
            "CRM_INTEGRATION_URL": "https://crm.example.com/api/integrations/leads",
            "CRM_INTEGRATION_API_KEY": API_KEY,
            "CRM_INTEGRATION_SIGNING_SECRET": SIGNING_SECRET,
        },
    )
    def test_capturing_a_lead_with_a_phone_enqueues_but_never_calls_crm(self):
        """Delivery is manual-trigger-only: capturing a lead must never, by
        itself, make an outbound call to CRM -- only POST /api/leads/sync-crm
        (or the background... there is no background worker, on purpose)
        does that."""
        body = LeadCaptureRequest(
            agent_id=self.agent.id,
            widget_key="widget-key-1",
            visitor_id="visitor-1",
            answers={"name": "Priya", "email": "priya@example.com", "phone": "919876543210"},
        )
        with patch("crm_outbox_service.httpx.post") as post:
            capture_lead(body, self.db)

        post.assert_not_called()
        lead = self.db.scalar(select(Lead))
        self.assertIsNone(lead.crm_synced_at)
        event = self.db.scalar(select(CrmOutboxEvent))
        self.assertEqual("pending", event.status)

    @patch.dict(
        os.environ,
        {
            "CRM_INTEGRATION_URL": "https://crm.example.com/api/integrations/leads",
            "CRM_INTEGRATION_API_KEY": API_KEY,
            "CRM_INTEGRATION_SIGNING_SECRET": SIGNING_SECRET,
        },
    )
    def test_sync_crm_now_delivers_what_capture_enqueued(self):
        """The two-step, explicit flow this is meant to replace the old
        automatic one with: capture (enqueues only), then a deliberate
        POST /api/leads/sync-crm call (delivers)."""
        body = LeadCaptureRequest(
            agent_id=self.agent.id,
            widget_key="widget-key-1",
            visitor_id="visitor-1",
            answers={"name": "Priya", "email": "priya@example.com", "phone": "919876543210"},
        )
        with patch("crm_outbox_service.httpx.post") as post:
            capture_lead(body, self.db)
            post.assert_not_called()  # still true right after capture

            post.return_value = MagicMock(status_code=201)
            post.return_value.json.side_effect = lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            with patch("crm_credentials_service.socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO):
                result = self.sync_via_service_key(self.tenant.id)

        post.assert_called_once()
        self.assertEqual(1, result["delivered"])
        lead = self.db.scalar(select(Lead))
        self.assertIsNotNone(lead.crm_synced_at)

    def sync_via_service_key(self, tenant_id):
        """Drives sync_crm_now the way CRM's own "Sync Chatbot Leads"
        button does -- a shared service key plus an explicit tenant_id,
        rather than a real user JWT (exercised separately, in
        test_sync_crm_service_key.py)."""
        from routers.leads import SyncTriggerRequest

        with patch.dict(os.environ, {"CRM_SYNC_TRIGGER_API_KEY": "test-only-sync-key"}):
            return sync_crm_now(
                body=SyncTriggerRequest(tenant_id=tenant_id),
                x_sync_api_key="test-only-sync-key",
                db=self.db,
            )

    def test_sync_crm_now_only_delivers_the_calling_tenants_events(self):
        other_tenant = Tenant(name="Other Co", widget_key="widget-key-2")
        self.db.add(other_tenant)
        self.db.flush()
        other_agent = Agent(tenant_id=other_tenant.id, name="Other Bot", channel="website", tone="friendly", lead_capture_fields=LEAD_FIELDS)
        self.db.add(other_agent)
        self.db.commit()

        with patch("crm_outbox_service.httpx.post"):
            capture_lead(
                LeadCaptureRequest(
                    agent_id=self.agent.id, widget_key="widget-key-1", visitor_id="v1",
                    answers={"name": "A", "email": "a@example.com", "phone": "919000000001"},
                ),
                self.db,
            )
            capture_lead(
                LeadCaptureRequest(
                    agent_id=other_agent.id, widget_key="widget-key-2", visitor_id="v2",
                    answers={"name": "B", "email": "b@example.com", "phone": "919000000002"},
                ),
                self.db,
            )

        with patch.dict(
            os.environ,
            {
                "CRM_INTEGRATION_URL": "https://crm.example.com/api/integrations/leads",
                "CRM_INTEGRATION_API_KEY": API_KEY,
                "CRM_INTEGRATION_SIGNING_SECRET": SIGNING_SECRET,
            },
        ), patch("crm_outbox_service.httpx.post", return_value=MagicMock(status_code=201)) as post, \
                patch("crm_credentials_service.socket.getaddrinfo", return_value=_SAFE_PUBLIC_ADDRINFO):
            post.return_value.json.side_effect = lambda: {"results":[{"event_id":json.loads(post.call_args.kwargs["content"])["event_id"],"status":"accepted"}]}
            result = self.sync_via_service_key(self.tenant.id)

        self.assertEqual(1, result["delivered"])
        post.assert_called_once()
        other_lead = self.db.scalar(select(Lead).where(Lead.tenant_id == other_tenant.id))
        self.assertIsNone(other_lead.crm_synced_at)

    def test_capturing_a_lead_with_phone_made_optional_and_omitted_never_calls_crm(self):
        """CRM requires a phone; when an agent has configured phone as
        optional and the visitor skips it, capture still succeeds locally
        but nothing is pushed -- enqueue_lead's own no-phone skip, exercised
        through the real endpoint rather than called directly."""
        self.agent.lead_capture_fields = [
            {"key": "name", "label": "Name", "type": "text", "mode": "required"},
            {"key": "email", "label": "Email", "type": "email", "mode": "required"},
            {"key": "phone", "label": "Phone", "type": "phone", "mode": "optional"},
        ]
        self.db.commit()
        body = LeadCaptureRequest(
            agent_id=self.agent.id,
            widget_key="widget-key-1",
            visitor_id="visitor-2",
            answers={"name": "No Phone", "email": "nophone@example.com"},
        )
        with patch("crm_outbox_service.httpx.post") as post:
            capture_lead(body, self.db)
        post.assert_not_called()
        lead = self.db.scalar(select(Lead))
        self.assertIsNone(lead.phone)
        self.assertIsNone(lead.crm_synced_at)


class CrossTenantCapturePathTests(unittest.TestCase):
    """Tenant identity for /api/leads/capture always comes from widget_key
    (server-resolved), never from client-supplied IDs -- these prove an
    attacker who knows another tenant's agent_id/conversation state still
    cannot write or read across the tenant boundary."""

    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant_a = Tenant(name="Tenant A", widget_key="widget-key-a")
        self.tenant_b = Tenant(name="Tenant B", widget_key="widget-key-b")
        self.db.add_all([self.tenant_a, self.tenant_b])
        self.db.flush()
        self.agent_a = Agent(tenant_id=self.tenant_a.id, name="Bot A", channel="website", tone="friendly", lead_capture_fields=LEAD_FIELDS)
        self.agent_b = Agent(tenant_id=self.tenant_b.id, name="Bot B", channel="website", tone="friendly", lead_capture_fields=LEAD_FIELDS)
        self.db.add_all([self.agent_a, self.agent_b])
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_tenant_a_widget_key_cannot_capture_a_lead_using_tenant_bs_agent(self):
        body = LeadCaptureRequest(
            agent_id=self.agent_b.id,  # belongs to tenant B
            widget_key="widget-key-a",  # but calling as tenant A
            visitor_id="visitor-1",
            answers={"name": "Eve", "email": "eve@example.com", "phone": "919000000099"},
        )
        with self.assertRaises(HTTPException) as ctx:
            capture_lead(body, self.db)
        self.assertEqual(404, ctx.exception.status_code)
        self.assertEqual([], list(self.db.scalars(select(Lead))))
        self.assertEqual([], list(self.db.scalars(select(Conversation))))

    def test_tenant_bs_lead_is_not_visible_or_mergeable_from_tenant_as_capture(self):
        """Same visitor_id captured against both tenants (plausible if a
        widget script were ever misconfigured) must still produce two
        separate leads, never one merged/cross-tenant record."""
        with patch("crm_outbox_service.httpx.post"):
            capture_lead(
                LeadCaptureRequest(
                    agent_id=self.agent_a.id, widget_key="widget-key-a", visitor_id="same-visitor",
                    answers={"name": "A-side", "email": "a@example.com", "phone": "919000000001"},
                ),
                self.db,
            )
            capture_lead(
                LeadCaptureRequest(
                    agent_id=self.agent_b.id, widget_key="widget-key-b", visitor_id="same-visitor",
                    answers={"name": "B-side", "email": "b@example.com", "phone": "919000000002"},
                ),
                self.db,
            )
        leads = list(self.db.scalars(select(Lead)))
        self.assertEqual(2, len(leads))
        self.assertEqual({self.tenant_a.id, self.tenant_b.id}, {lead.tenant_id for lead in leads})
        names = {lead.tenant_id: lead.name for lead in leads}
        self.assertEqual("A-side", names[self.tenant_a.id])
        self.assertEqual("B-side", names[self.tenant_b.id])


if __name__ == "__main__":
    unittest.main()
