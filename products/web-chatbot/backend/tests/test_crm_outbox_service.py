import hashlib
import hmac
import json
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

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


import crm_outbox_service
from database import Base
from models import Agent, Conversation, CrmOutboxEvent, Lead, Tenant
from routers.leads import capture_lead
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
        self.agent = Agent(tenant_id=self.tenant.id, name="Support Bot", channel="website", tone="friendly")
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

        with patch("crm_outbox_service.httpx.post") as post:
            post.return_value = MagicMock(status_code=201)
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

        with patch("crm_outbox_service.httpx.post", side_effect=Exception("connection refused")):
            delivered = crm_outbox_service.deliver_pending(self.db)

        self.assertEqual(0, delivered)
        event = self.db.scalar(select(CrmOutboxEvent))
        self.assertEqual("failed", event.status)
        self.assertEqual(1, event.attempt_count)
        self.assertIn("connection refused", event.last_error)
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
        self.agent = Agent(tenant_id=self.tenant.id, name="Support Bot", channel="website", tone="friendly")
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
    def test_capturing_a_lead_with_a_phone_pushes_to_crm(self):
        body = LeadCaptureRequest(
            agent_id=self.agent.id,
            widget_key="widget-key-1",
            visitor_id="visitor-1",
            answers={"name": "Priya", "email": "priya@example.com", "phone": "919876543210"},
        )
        with patch("crm_outbox_service.httpx.post") as post:
            post.return_value = MagicMock(status_code=201)
            capture_lead(body, self.db)

        post.assert_called_once()
        lead = self.db.scalar(select(Lead))
        self.assertIsNotNone(lead.crm_synced_at)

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


if __name__ == "__main__":
    unittest.main()
