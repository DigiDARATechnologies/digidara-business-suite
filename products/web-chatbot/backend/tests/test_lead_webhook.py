import os
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
import hashlib
import hmac
import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.mysql import DATETIME

@compiles(DATETIME, "sqlite")
def sqlite_datetime(*args, **kwargs):
    return "DATETIME"

from database import Base
from models import Tenant, Lead, Message
import lead_webhook_service as s
from routers import lead_webhook as routes
from auth import AuthenticatedUser
from fastapi import HTTPException


class LeadWebhookTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.a, self.b = Tenant(name="A"), Tenant(name="B")
        self.db.add_all([self.a, self.b]); self.db.commit()
        self.validation = patch.object(s, "validate_url")
        self.validation.start(); self.addCleanup(self.validation.stop)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)

    def configure(self, auto=True):
        return s.save(self.db, self.a.id, "https://hooks.example.com/lead", auto)

    def lead(self, tenant=None, **kw):
        row = Lead(tenant_id=(tenant or self.a).id, conversation_id="c", name="Ada", **kw)
        self.db.add(row); self.db.commit()
        return row

    def test_secret_is_encrypted_and_returned_only_once(self):
        result = self.configure()
        self.assertIn("signing_secret", result)
        self.assertNotIn(result["signing_secret"], self.db.get(s.WebhookSetting, self.a.id).credential)
        self.assertNotIn("signing_secret", s.settings(self.db, self.a.id))
        self.assertNotIn("signing_secret", self.configure())

    def test_settings_and_history_are_tenant_scoped(self):
        self.configure(); lead = self.lead()
        s.enqueue(self.db, self.db.get(s.WebhookSetting, self.a.id), lead); self.db.commit()
        self.assertFalse(s.settings(self.db, self.b.id)["configured"])
        self.assertEqual([], s.history(self.db, self.b.id))

    def test_mismatched_tenant_is_rejected(self):
        self.configure()
        with self.assertRaises(ValueError):
            s.enqueue(self.db, self.db.get(s.WebhookSetting, self.a.id), self.lead(self.b))

    def test_queue_is_idempotent_and_accepts_email_only_lead(self):
        self.configure(); lead = self.lead(email="ada@example.com")
        config = self.db.get(s.WebhookSetting, self.a.id)
        self.assertTrue(s.enqueue(self.db, config, lead))
        self.assertFalse(s.enqueue(self.db, config, lead))
        self.assertEqual("ada@example.com", s.payload(lead)["lead"]["email"])

    def test_generic_2xx_is_delivery_and_does_not_mark_crm_synced(self):
        self.configure(); lead = self.lead()
        config = self.db.get(s.WebhookSetting, self.a.id)
        s.enqueue(self.db, config, lead); self.db.commit()
        with patch.object(s, "post", return_value=204):
            self.assertEqual(1, s.deliver(self.db, config))
            self.assertEqual(0, s.deliver(self.db, config))
        self.assertIsNone(lead.crm_synced_at)
        self.assertEqual("delivered", s.history(self.db, self.a.id)[0]["status"])

    def test_failures_retry_without_leaking_response_or_url(self):
        self.configure(); config = self.db.get(s.WebhookSetting, self.a.id)
        s.enqueue(self.db, config, self.lead()); self.db.commit()
        with patch.object(s, "post", side_effect=RuntimeError("SECRET https://private.example/token")):
            s.deliver(self.db, config)
        row = self.db.scalar(select(s.WebhookDelivery))
        self.assertEqual("RuntimeError", row.error)
        self.assertEqual(1, row.attempts)
        self.assertGreater(row.due_at, datetime.utcnow())
        row.attempts = 7; row.due_at = datetime.utcnow() - timedelta(seconds=1); self.db.commit()
        with patch.object(s, "post", return_value=500): s.deliver(self.db, config)
        self.db.refresh(row); self.assertEqual("exhausted", row.status)

    def test_endpoint_change_does_not_send_old_queue_to_new_destination(self):
        self.configure(); config = self.db.get(s.WebhookSetting, self.a.id)
        s.enqueue(self.db, config, self.lead()); self.db.commit()
        s.save(self.db, self.a.id, "https://new.example.com/lead", True)
        with patch.object(s, "post") as post:
            s.deliver(self.db, config); post.assert_not_called()

    def test_disabled_auto_pauses_automatic_but_not_manual_queue(self):
        self.configure(False); config = self.db.get(s.WebhookSetting, self.a.id)
        s.enqueue(self.db, config, self.lead()); self.db.commit()
        with patch.object(s, "post", return_value=200) as post:
            s.deliver(self.db, config); post.assert_not_called()
            row = self.db.scalar(select(s.WebhookDelivery)); row.manual = True; self.db.commit()
            self.assertEqual(1, s.deliver(self.db, config))

    def test_remove_cancels_pending_and_rotation_is_tenant_scoped(self):
        secret = self.configure()["signing_secret"]
        self.assertNotEqual(secret, s.rotate(self.db, self.a.id)["signing_secret"])
        with self.assertRaises(ValueError): s.rotate(self.db, self.b.id)
        s.enqueue(self.db, self.db.get(s.WebhookSetting, self.a.id), self.lead()); self.db.commit()
        s.remove(self.db, self.a.id)
        self.assertEqual("cancelled", s.history(self.db, self.a.id)[0]["status"])

    def test_worker_does_not_backfill_and_summary_has_separate_event(self):
        old = self.lead(created_at=datetime.utcnow() - timedelta(days=1))
        self.configure()
        new = Lead(tenant_id=self.a.id, conversation_id="new", name="New", conversation_summary="Wants a quote", summary_message_count=4)
        self.db.add(new); self.db.commit()
        with patch.object(s, "SessionLocal", return_value=Session(self.engine)), patch.object(s, "post", return_value=200):
            s.tick()
        rows = list(self.db.scalars(select(s.WebhookDelivery)))
        self.assertEqual(2, len(rows))
        self.assertTrue(all(old.id not in r.event_key for r in rows))
        self.assertEqual({"lead.added", "lead.updated"}, {json.loads(r.payload)["event"] for r in rows})

    def test_post_signs_exact_body_and_disallows_redirects(self):
        body = {"event": "lead.added", "event_id": "unique", "lead": {"name": "Tamil தமிழ்"}}
        client = MagicMock(); client.post.return_value.status_code = 302
        with patch.object(s.httpx, "Client") as factory, patch.object(s.time, "time", return_value=1000):
            factory.return_value.__enter__.return_value = client
            self.assertEqual(302, s.post({"url": "https://hooks.example.com", "secret": "test"}, body))
        self.assertFalse(factory.call_args.kwargs["follow_redirects"])
        self.assertFalse(factory.call_args.kwargs["trust_env"])
        args = client.post.call_args.kwargs
        sig = hmac.new(b"test", b"1000." + args["content"], hashlib.sha256).hexdigest()
        self.assertEqual("sha256=" + sig, args["headers"]["X-DigiDARA-Signature"])
        self.assertEqual("unique", args["headers"]["Idempotency-Key"])

    def test_members_cannot_manage_webhook(self):
        with self.assertRaises(HTTPException) as ctx:
            routes.owner(AuthenticatedUser("u", self.a.id, "user@example.com", "member"))
        self.assertEqual(403, ctx.exception.status_code)

    def test_manual_send_filters_tier_deduplicates_and_never_queues_other_tenant(self):
        self.configure(False)
        selected = self.lead(lead_score="Hot")
        self.db.add(Message(tenant_id=self.a.id, conversation_id=selected.conversation_id, sender="visitor", text="Interested"))
        self.db.add(Lead(tenant_id=self.a.id, conversation_id="cold", lead_score="Cold"))
        self.db.add(Lead(tenant_id=self.b.id, conversation_id="other", lead_score="Hot"))
        self.db.commit()
        with patch.object(s, "post") as post:
            self.assertEqual(1, s.send_now(self.db, self.a.id, ["hot"])["queued"])
            self.assertEqual(0, s.send_now(self.db, self.a.id, ["hot"])["queued"])
            post.assert_not_called()
        row = self.db.scalar(select(s.WebhookDelivery))
        self.assertTrue(row.manual)
        self.assertEqual(selected.id, json.loads(row.payload)["lead"]["id"])


class URLSafetyTests(unittest.TestCase):
    def test_rejects_non_https_private_credentials_and_ports(self):
        for url in ["http://example.com", "https://u:p@example.com", "https://example.com:8443", "https://example.com/#fragment", "https://127.0.0.1", "https://169.254.169.254"]:
            with self.subTest(url=url), self.assertRaises(ValueError): s.validate_url(url)

    def test_dns_is_checked_again_at_delivery(self):
        with patch.object(s, "validate_safe_https_endpoint", side_effect=ValueError("private")), patch.object(s.httpx, "Client") as client:
            with self.assertRaises(ValueError): s.post({"url": "https://example.com", "secret": "test"}, {"event": "test"})
            client.assert_not_called()
