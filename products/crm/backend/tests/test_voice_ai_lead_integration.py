import hashlib
import hmac
import json
import os
import time
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-voice-secret-key-over-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-voice-jwt-key-over-32-bytes!!"

from app import create_app
from extensions import db
from models import ActivityLog, IntegrationReceipt, Lead, Tenant, TenantSyncSource

API_KEY = "voice-api-key"
SIGNING_SECRET = "voice-signing-secret"


class VoiceAILeadIntegrationTestCase(unittest.TestCase):
    """Receiver-side tests for Voice AI -> CRM pushes.

    Contract: POST /api/integrations/leads with X-CRM-API-Key,
    X-CRM-Timestamp and X-CRM-Signature = HMAC-SHA256(secret, "ts." + body);
    idempotent upsert keyed on (source_system, external_id).
    """

    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            CRM_INTEGRATION_API_KEY=API_KEY,
            CRM_INTEGRATION_SIGNING_SECRET=SIGNING_SECRET,
            INTEGRATION_ALLOWED_SOURCES=["voice_ai", "website", "chatbot", "whatsapp", "google_form"],
            GROQ_API_KEY="",
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()
        # Voice AI leads are accepted only from a workspace linked in Settings.
        db.session.add(TenantSyncSource(crm_tenant_id=1, source_system="voice_ai", source_tenant_id="1"))
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def signed_headers(self, body, timestamp=None, secret=SIGNING_SECRET, api_key=API_KEY, signature=None):
        timestamp = timestamp or str(int(time.time()))
        if signature is None:
            signature = hmac.new(
                secret.encode(),
                timestamp.encode() + b"." + body,
                hashlib.sha256,
            ).hexdigest()
        return {
            "Content-Type": "application/json",
            "X-CRM-API-Key": api_key,
            "X-CRM-Timestamp": timestamp,
            "X-CRM-Signature": signature,
        }

    def post(self, payload, **header_kwargs):
        body = json.dumps(payload, separators=(",", ":")).encode()
        return self.client.post("/api/integrations/leads", data=body, headers=self.signed_headers(body, **header_kwargs))

    def voice_payload(self, **overrides):
        payload = {
            "event_id": "voice.call.completed:1",
            "event_type": "voice.call.completed",
            "source_system": "voice_ai",
            "source": "inperson",
            "external_id": "voice-ai:call:1",
            "external_created_at": "2026-09-12T10:44:00Z",
            "tenant_id": 1,
            "name": "Priya",
            "phone": "919876543210",
            "email": "priya@example.com",
            "service": "GenAI Course",
            "lead_category": "course",
            "course_name": "GenAI Course",
            "summary": "Wanted course fee details; callback on Monday",
            "lead_score": 80,
            "outcome": "callback_requested",
        }
        payload.update(overrides)
        return payload

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_voice_call_event_creates_lead(self, acknowledgement):
        response = self.post(self.voice_payload())
        self.assertEqual(response.status_code, 201)
        lead = Lead.query.one()
        self.assertEqual(lead.source_system, "voice_ai")
        self.assertEqual(lead.source, "inperson")
        self.assertEqual(lead.external_id, "voice-ai:call:1")
        self.assertEqual(lead.name, "Priya")
        self.assertEqual(lead.phone, "919876543210")
        self.assertEqual(lead.email, "priya@example.com")
        self.assertEqual(lead.course_name, "GenAI Course")
        self.assertEqual(lead.status, "new")
        self.assertIsNotNone(lead.ai_scored_at)
        acknowledgement.assert_called_once()

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_duplicate_delivery_updates_same_lead(self, acknowledgement):
        first = self.post(self.voice_payload(summary="First call summary"))
        self.assertEqual(first.status_code, 201)
        second = self.post(self.voice_payload(event_id="voice.call.completed:2", external_id="voice-ai:call:2", summary="Second call summary"))
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.get_json()["created"], 0)
        self.assertEqual(second.get_json()["updated"], 1)
        self.assertEqual(1, Lead.query.count())
        self.assertIn("First call summary", Lead.query.one().notes)
        self.assertIn("Second call summary", ActivityLog.query.filter_by(action="integration_note_added").one().meta)

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_import_preserves_existing_lifecycle_notes_and_category_fields(self, acknowledgement):
        existing = Lead(name="Keep", phone="919876543210", email="keep@example.com", service="Keep service",
                        status="won", notes="Manual notes", lead_category="business",
                        company="Keep company", business_name="Keep business", business_requirement="Keep requirement", tenant_id=1)
        db.session.add(existing)
        db.session.commit()
        response = self.post(self.voice_payload(name="", email="", status="new", lead_category="course", course_name="", service=""))
        self.assertEqual(response.status_code, 200)
        db.session.refresh(existing)
        self.assertEqual((existing.name, existing.email, existing.service), ("Keep", "keep@example.com", "Keep service"))
        self.assertEqual((existing.status, existing.notes), ("won", "Manual notes"))
        self.assertEqual((existing.company, existing.business_name, existing.business_requirement), ("Keep company", "Keep business", "Keep requirement"))
        self.assertIsNone(existing.assigned_to)
        self.assertIn("Wanted course fee", ActivityLog.query.filter_by(action="integration_note_added").one().meta)
        acknowledgement.assert_not_called()

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_event_replay_returns_original_receipt_without_updating(self, acknowledgement):
        first = self.post(self.voice_payload()).get_json()
        again = self.post(self.voice_payload(name="Changed", summary="Changed summary")).get_json()
        self.assertEqual(again["results"][0]["status"], "accepted")
        self.assertTrue(again["results"][0]["replayed"])
        self.assertEqual(again["results"][0]["lead_id"], first["results"][0]["lead_id"])
        self.assertEqual((again["created"], again["updated"]), (0, 0))
        self.assertEqual(Lead.query.one().name, "Priya")
        self.assertEqual(ActivityLog.query.filter_by(action="integration_lead_received").count(), 1)
        self.assertEqual(IntegrationReceipt.query.count(), 1)
        acknowledgement.assert_called_once()

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_automation_native_course_maps_to_required_custom_select_both_channels(self, acknowledgement):
        from models import CompanySettings
        from services.lead_customization_service import fresh_config
        configuration = fresh_config()
        configuration["forms"][0]["fields"].append({"key":"cf_course", "label":"Course Name", "type":"select",
            "visible":True, "required":True, "options":[{"key":"python", "label":"Python", "active":True}]})
        db.session.add(CompanySettings(tenant_id=1,lead_customization_json=json.dumps(configuration)))
        db.session.add(TenantSyncSource(crm_tenant_id=1,source_system="chatbot",source_tenant_id="automation"))
        db.session.commit()
        for n,channel in enumerate(("website","whatsapp")):
            with self.subTest(channel=channel):
                payload={"source_system":"chatbot", "tenant_id":"automation", "channel":channel,
                         "event_id":f"migration-{channel}", "external_id":f"migration-{channel}",
                         "name":"Imported", "phone":f"987654321{n}", "course_name":"Python"}
                response=self.post(payload)
                self.assertEqual(response.status_code,201,response.get_json())
                self.assertEqual(response.get_json()["results"][0]["status"],"accepted")
        self.assertEqual(Lead.query.count(),2)

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_historical_import_form_accepts_incomplete_course_without_weakening_default(self, acknowledgement):
        from models import CompanySettings
        from services.lead_customization_service import fresh_config
        from services.historical_import_form import with_historical_import_form
        configuration=fresh_config()
        configuration["forms"][0]["fields"].append({"key":"cf_course", "label":"Course Name", "type":"text", "required":True, "visible":True})
        configuration=with_historical_import_form(configuration)
        db.session.add(CompanySettings(tenant_id=1,lead_customization_json=json.dumps(configuration)))
        db.session.add(TenantSyncSource(crm_tenant_id=1,source_system="chatbot",source_tenant_id="automation"))
        db.session.commit()
        for n,channel in enumerate(("website","whatsapp")):
            payload={"source_system":"chatbot", "tenant_id":"automation", "channel":channel,
                     "event_id":f"historical-{channel}", "external_id":f"historical-{channel}",
                     "name":"Historical", "phone":f"987654320{n}", "notes":"Original historical note"}
            self.assertEqual(self.post(payload).status_code,422)
            payload["lead_form_key"]="historical_import"
            response=self.post(payload)
            self.assertEqual(response.status_code,201,response.get_json())
            lead=Lead.query.filter_by(phone=payload["phone"]).one()
            self.assertEqual(lead.lead_form_key,"historical_import")
            self.assertIsNone(lead.course_name)
            self.assertIn("Original historical note",lead.notes)

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_missing_custom_field_can_be_redelivered_after_config_fix(self, acknowledgement):
        from models import CompanySettings
        from services.lead_customization_service import fresh_config
        configuration = fresh_config()
        field = {"key": "cf_required_course", "label": "Course Name", "type": "text", "visible": True, "required": True}
        configuration["forms"][0]["fields"].append(field)
        settings = CompanySettings(tenant_id=1, lead_customization_json=json.dumps(configuration))
        db.session.add(settings)
        db.session.commit()
        first = self.post(self.voice_payload())
        self.assertEqual(first.status_code, 422)
        self.assertEqual(first.get_json()["results"][0]["reason"], "Course Name is required")
        self.assertEqual(IntegrationReceipt.query.count(), 0)
        field["required"] = False
        settings.lead_customization_json = json.dumps(configuration)
        db.session.commit()
        second = self.post(self.voice_payload())
        self.assertEqual(second.status_code, 201)
        self.assertEqual(second.get_json()["results"][0]["status"], "accepted")
        self.assertEqual(IntegrationReceipt.query.count(), 1)
        acknowledgement.assert_called_once()

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_mixed_batch_returns_per_event_outcomes(self, acknowledgement):
        response = self.post([self.voice_payload(), self.voice_payload(event_id="bad", external_id="bad", phone="")])
        data = response.get_json()
        self.assertEqual(data["counts"], {"accepted": 1, "skipped": 1, "failed": 0})
        self.assertEqual([r["status"] for r in data["results"]], ["accepted", "skipped"])

    @patch("routes.integrations._ingest_rows_unreceipted", side_effect=RuntimeError("sensitive database details"))
    def test_failure_has_explicit_sanitized_result(self, _ingest):
        response = self.post(self.voice_payload())
        self.assertEqual(response.status_code, 503)
        result = response.get_json()["results"][0]
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("sensitive", result["reason"])
        self.assertEqual(Lead.query.count(), 0)
        self.assertEqual(IntegrationReceipt.query.count(), 0)

    def test_database_enforces_one_source_workspace_per_crm_tenant(self):
        from sqlalchemy.exc import IntegrityError
        db.session.add(TenantSyncSource(crm_tenant_id=1, source_system="voice_ai", source_tenant_id="999"))
        with self.assertRaises(IntegrityError):
            db.session.commit()
        db.session.rollback()

    def test_missing_phone_is_skipped(self):
        response = self.post(self.voice_payload(phone=""))
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["skipped"][0]["reason"], "Phone is required")
        self.assertEqual(0, Lead.query.count())

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_missing_name_falls_back_to_voice_ai_caller(self, acknowledgement):
        response = self.post(self.voice_payload(name=""))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Lead.query.one().name, "Voice AI Caller")

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_voice_call_context_is_mapped_into_notes(self, acknowledgement):
        response = self.post(self.voice_payload(
            qualification="qualified",
            qualification_summary="Course fee enquiry; follow-up Monday",
            followup_required=True,
            followup_date="2026-09-14",
            event_id="voice.call.completed:42",
            call_reference="plivo-call-abc",
        ))
        self.assertEqual(response.status_code, 201)
        lead = Lead.query.one()
        # Voice's call qualification is a call outcome, NOT the educational
        # qualification column.
        self.assertIsNone(lead.qualification)
        notes = lead.notes
        self.assertIn("Call summary:", notes)
        self.assertIn("Qualification: qualified", notes)
        self.assertIn("Qualification summary: Course fee enquiry", notes)
        self.assertIn("Lead score: 80", notes)
        self.assertIn("Outcome: callback_requested", notes)
        self.assertIn("Follow-up required: True", notes)
        self.assertIn("Follow-up date: 2026-09-14", notes)
        self.assertIn("Voice event: voice.call.completed:42", notes)
        self.assertIn("Call reference: plivo-call-abc", notes)

    def test_invalid_api_key_rejected(self):
        response = self.post(self.voice_payload(), api_key="wrong-key")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(0, Lead.query.count())

    def test_expired_timestamp_rejected(self):
        response = self.post(self.voice_payload(), timestamp=str(int(time.time()) - 400))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["message"], "Integration timestamp expired")

    def test_invalid_signature_rejected(self):
        body = json.dumps(self.voice_payload(), separators=(",", ":")).encode()
        response = self.client.post(
            "/api/integrations/leads",
            data=body,
            headers=self.signed_headers(body, signature="0" * 64),
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["message"], "Invalid integration signature")

    def test_wrong_signing_secret_rejected(self):
        response = self.post(self.voice_payload(), secret="a-completely-different-secret")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(0, Lead.query.count())

    def test_disallowed_source_system_is_skipped(self):
        response = self.post(self.voice_payload(source_system="fax", external_id="voice-ai:call:9"))
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["skipped"][0]["reason"], "Source system is not allowed")
        self.assertEqual(0, Lead.query.count())

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_phone_matching_updates_existing_lead(self, acknowledgement):
        """Existing (phone, source) matching behaviour is preserved."""
        existing = Lead(name="Old Name", phone="919876543210", service="Course Enquiry",
                        source="inperson", source_system="legacy_import", external_id="old-1", tenant_id=1)
        db.session.add(existing)
        db.session.commit()
        response = self.post(self.voice_payload(external_id="voice-ai:call:7"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["updated"], 1)
        self.assertEqual(1, Lead.query.count())
        lead = Lead.query.one()
        self.assertEqual(lead.name, "Priya")
        self.assertEqual(lead.source_system, "voice_ai")
        self.assertEqual(lead.external_id, "voice-ai:call:7")

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_transcript_is_never_stored(self, acknowledgement):
        response = self.post(self.voice_payload(transcript="RAW TRANSCRIPT BODY"))
        self.assertEqual(response.status_code, 201)
        notes = Lead.query.one().notes
        self.assertNotIn("RAW TRANSCRIPT BODY", notes)

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_unlinked_voice_workspace_is_rejected_without_legacy_fallback(self, acknowledgement):
        response = self.post(self.voice_payload(tenant_id=999, external_id="voice-ai:call:99"))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(0, Lead.query.count())

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_linked_voice_workspace_lands_in_its_mapped_crm_tenant(self, acknowledgement):
        db.session.add(Tenant(id=7, name="Mapped", slug="mapped", status="active"))
        db.session.add(TenantSyncSource(crm_tenant_id=7, source_system="voice_ai", source_tenant_id="42"))
        db.session.commit()
        response = self.post(self.voice_payload(tenant_id=42, external_id="voice-ai:call:42"))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(7, Lead.query.one().tenant_id)


    @patch("routes.integrations.send_lead_acknowledgement")
    def test_voice_ai_label_becomes_the_lead_temperature(self, acknowledgement):
        response = self.post(self.voice_payload(qualification="hot", external_id="voice-ai:call:50"))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Lead.query.one().tag, "hot")

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_unrated_voice_lead_keeps_crms_own_temperature(self, acknowledgement):
        response = self.post(self.voice_payload(qualification=None, external_id="voice-ai:call:51"))
        self.assertEqual(response.status_code, 201)
        self.assertIn(Lead.query.one().tag, ("hot", "warm", "cold"))

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_automation_is_unlinked_until_explicit_mapping_and_preserves_existing_data(self, acknowledgement):
        payload = self.voice_payload(source_system="chatbot",source="chatbot",tenant_id="automation-uuid",event_id="chatbot.lead.captured:1",external_id="chatbot:lead:1",notes="Automation summary")
        self.assertEqual(self.post(payload).status_code,409)
        db.session.add(TenantSyncSource(crm_tenant_id=1,source_system="chatbot",source_tenant_id="automation-uuid"))
        existing = Lead(tenant_id=1,name="Manual",phone=payload["phone"],status="won",notes="Manual notes",service="Existing",company="Preserve")
        db.session.add(existing);db.session.commit()
        response = self.post(payload)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.get_json()["results"][0]["status"],"accepted")
        self.assertEqual((existing.status,existing.notes,existing.company),("won","Manual notes","Preserve"))
        self.assertIn("Automation summary",ActivityLog.query.filter_by(action="integration_note_added").one().meta)
        self.post({**payload,"name":"Replay change"})
        self.assertEqual(existing.name,"Priya")
        self.assertEqual(IntegrationReceipt.query.count(),1)
        acknowledgement.assert_not_called()


    @patch("routes.integrations.send_lead_acknowledgement")
    def test_automation_channels_are_stored_without_changing_integration_identity(self, ack):
        db.session.add(TenantSyncSource(crm_tenant_id=1,source_system="chatbot",source_tenant_id="automation-uuid"));db.session.commit()
        for index,(channel,expected) in enumerate((("website","chatbot"),("widget","chatbot"),("chatbot","chatbot"),("whatsapp","whatsapp"),("instagram","instagram"),("messenger","messenger"))):
            with self.subTest(channel=channel):
                payload={"source_system":"chatbot","source":"chatbot","channel":channel,"tenant_id":"automation-uuid","event_id":f"channel-event-{index}","external_id":f"chatbot:lead:{index}","name":"Test Lead","phone":f"919876540{index:02d}"}
                response=self.post(payload)
                self.assertIn(response.status_code,(200,201))
                lead=Lead.query.filter_by(external_id=payload["external_id"]).one()
                self.assertEqual((lead.source,lead.source_channel,lead.source_system),(expected,expected,"chatbot"))
                self.assertEqual(lead.to_dict()["source_channel"],expected)
                self.assertIsNone(lead.assigned_to)
                self.post(payload)
                self.assertEqual(Lead.query.filter_by(external_id=payload["external_id"]).count(),1)

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_legacy_channel_is_unknown_and_bad_channel_is_not_accepted(self, ack):
        db.session.add(TenantSyncSource(crm_tenant_id=1,source_system="chatbot",source_tenant_id="automation-uuid"));db.session.commit()
        payload={"source_system":"chatbot","source":"chatbot","tenant_id":"automation-uuid","event_id":"legacy-source-event","external_id":"chatbot:lead:legacy","name":"Legacy","phone":"919876543212"}
        self.assertIn(self.post(payload).status_code,(200,201))
        self.assertIsNone(Lead.query.one().source_channel)
        bad={**payload,"channel":"unknown-platform","event_id":"bad-source-event","external_id":"chatbot:lead:bad","phone":"919876543213"}
        self.assertEqual(self.post(bad).status_code,422)
        self.assertEqual(Lead.query.count(),1)

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_channel_metadata_preserves_matched_lead_business_fields(self, ack):
        db.session.add(TenantSyncSource(crm_tenant_id=1,source_system="chatbot",source_tenant_id="automation-uuid"))
        lead=Lead(tenant_id=1,service="Existing enquiry",name="Existing",phone="919876543214",source="website",status="won",notes="Original notes",lead_category="internship",internship_name="Keep internship")
        db.session.add(lead);db.session.commit()
        payload={"source_system":"chatbot","source":"chatbot","channel":"messenger","tenant_id":"automation-uuid","event_id":"metadata-event","external_id":"chatbot:lead:metadata","phone":lead.phone,"notes":"New conversation summary"}
        self.assertEqual(self.post(payload).status_code,200)
        db.session.refresh(lead)
        self.assertEqual((lead.source,lead.source_channel),("messenger","messenger"))
        self.assertEqual((lead.status,lead.notes,lead.internship_name),("won","Original notes","Keep internship"))

    @patch("routes.integrations.send_lead_acknowledgement")
    def test_other_integrations_cannot_forge_automation_channel(self, ack):
        self.assertIn(self.post(self.voice_payload(channel="instagram",source_channel="instagram")).status_code,(200,201))
        self.assertIsNone(Lead.query.one().source_channel)
        self.assertEqual(Lead.query.one().source_system,"voice_ai")

    def test_channel_filters_exclude_other_channels_unknown_imports_and_other_tenants(self):
        from flask_jwt_extended import create_access_token
        from models import User
        user=User(name="Admin",email="channel-filters@example.com",role="admin",tenant_id=1,is_active=1)
        user.set_password("TestPassw0rd!")
        db.session.add(user);db.session.add(Tenant(id=2,name="Other",slug="other",status="active"));db.session.flush()
        own={}
        for channel in ("chatbot","whatsapp","instagram","messenger"):
            lead=Lead(tenant_id=1,service="Channel enquiry",name=channel,phone=f"91987654{len(own):03d}",source=channel,source_system="chatbot",source_channel=channel)
            db.session.add(lead);db.session.flush();own[channel]=lead.id
        native=Lead(tenant_id=1,name="Native WhatsApp",service="Channel enquiry",phone="91987654998",source="whatsapp")
        unknown=Lead(tenant_id=1,name="Unknown legacy import",service="Channel enquiry",phone="91987654997",source="chatbot",source_system="chatbot")
        foreign=Lead(tenant_id=2,name="Foreign",service="Channel enquiry",phone="91987654996",source="instagram",source_system="chatbot",source_channel="instagram")
        db.session.add_all([native,unknown,foreign]);db.session.commit()
        headers={"Authorization":"Bearer "+create_access_token(identity=str(user.id))}
        for channel in own:
            response=self.client.get("/api/leads/",query_string={"source":channel},headers=headers)
            self.assertEqual(response.status_code,200)
            expected={own[channel]} | ({native.id} if channel=="whatsapp" else set())
            self.assertEqual({lead["id"] for lead in response.get_json()["items"]},expected)
        aggregate=self.client.get("/api/leads/",query_string={"source_system":"chatbot"},headers=headers)
        self.assertEqual({lead["id"] for lead in aggregate.get_json()["items"]},set(own.values())|{unknown.id})

if __name__ == "__main__":
    unittest.main()
