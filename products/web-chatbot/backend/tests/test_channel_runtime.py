"""Meta webhook channels: background replies, debounce, non-text messages, error logging."""
import hashlib
import hmac
import json
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


import channel_runtime
import routers.whatsapp as whatsapp_module
from channel_runtime import answer_jobs_now, non_text_marker
from crypto_utils import encrypt_token
from database import Base, SessionLocal
from fakes import LEAD_FIELDS, completion, fake_llm
from main import app
from models import Agent, Message, MessengerConnection, Tenant, WhatsAppConnection
from routers.messenger import _handle_inbound_message as messenger_inbound
from routers.whatsapp import _handle_inbound_message as whatsapp_inbound

VISITOR = "919800000001"


def wa_message(text, mid="m1", kind="text", **extra):
    base = {"id": mid, "from": VISITOR, "type": kind}
    if kind == "text":
        base["text"] = {"body": text}
    base.update(extra)
    return base


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant = Tenant(name="Acme")
        self.db.add(self.tenant)
        self.db.flush()
        self.agent = Agent(tenant_id=self.tenant.id, name="Bot", channel="whatsapp", tone="friendly", lead_capture_fields=LEAD_FIELDS)
        self.db.add(self.agent)
        self.db.flush()
        self.db.add(WhatsAppConnection(
            tenant_id=self.tenant.id, agent_id=self.agent.id, phone_number_id="phone-a", waba_id="w",
            access_token=encrypt_token("token-a"), display_phone_number="+1",
        ))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_a_burst_of_messages_is_answered_once_using_all_of_them(self):
        jobs = [whatsapp_inbound(self.db, "phone-a", wa_message(t, f"m{i}")) for i, t in enumerate(["hi", "I want Goa", "2 adults"])]
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Goa for 2 - lovely!")) as llm:
            results = answer_jobs_now(jobs, self.db)
        self.assertEqual([None, None, "Goa for 2 - lovely!"], results)
        llm.assert_called_once()
        send.assert_called_once()
        sent_history = " ".join(m["content"] for m in llm.call_args.args[0][1:])
        for text in ("hi", "I want Goa", "2 adults"):
            self.assertIn(text, sent_history)

    def test_messages_after_the_reply_start_a_new_exchange(self):
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("first"), completion("second")) as llm:
            answer_jobs_now([whatsapp_inbound(self.db, "phone-a", wa_message("one", "a"))], self.db)
            answer_jobs_now([whatsapp_inbound(self.db, "phone-a", wa_message("two", "b"))], self.db)
        self.assertEqual(2, llm.call_count)
        self.assertEqual(["first", "second"], [c.kwargs["text"] for c in send.call_args_list])

    def test_image_message_gets_a_natural_ai_reply_instead_of_silence(self):
        job = whatsapp_inbound(self.db, "phone-a", wa_message("", "img1", kind="image", image={"id": "x"}))
        with patch("routers.whatsapp.send_whatsapp_text") as send, \
                fake_llm(completion("I can only read text for now - could you type your question?")) as llm:
            answer_jobs_now([job], self.db)
        send.assert_called_once()
        self.assertIn("type your question", send.call_args.kwargs["text"])
        self.assertIn("[The visitor sent an image, which you cannot read.]", llm.call_args.args[0][-1]["content"])
        self.assertIn("only read text messages", llm.call_args.args[0][0]["content"])  # prompt tells the model how to react

    def test_voice_location_and_sticker_markers(self):
        self.assertIn("a voice message", non_text_marker("audio"))
        self.assertIn("a location", non_text_marker("location"))
        self.assertIn("a sticker", non_text_marker("sticker"))
        self.assertIn("an attachment", non_text_marker(""))

    def test_reactions_are_not_messages(self):
        self.assertIsNone(whatsapp_inbound(self.db, "phone-a", wa_message("", "r1", kind="reaction", reaction={"emoji": "x"})))
        self.assertEqual([], list(self.db.scalars(select(Message))))

    def test_interactive_button_reply_is_treated_as_text(self):
        job = whatsapp_inbound(self.db, "phone-a", wa_message("", "b1", kind="interactive", interactive={"button_reply": {"title": "Yes please"}}))
        self.assertIsNotNone(job)
        self.assertEqual("Yes please", self.db.scalar(select(Message)).text)

    def test_ai_failure_is_logged_with_the_conversation_id_and_nothing_is_sent(self):
        job = whatsapp_inbound(self.db, "phone-a", wa_message("hello"))
        with patch("routers.whatsapp.send_whatsapp_text") as send, patch("ai_engine.llm_complete", side_effect=RuntimeError("provider down")):
            with self.assertLogs("digidara.channels", level="ERROR") as logs:
                result = answer_jobs_now([job], self.db)
        self.assertEqual([None], result)
        send.assert_not_called()
        self.assertIn(job.conversation_id, "\n".join(logs.output))
        # the visitor's message was kept
        self.assertEqual(["hello"], [m.text for m in self.db.scalars(select(Message))])

    def test_a_failed_send_is_logged_with_the_conversation_id(self):
        job = whatsapp_inbound(self.db, "phone-a", wa_message("hello"))
        with patch("routers.whatsapp.send_whatsapp_text", side_effect=RuntimeError("graph 500")), fake_llm(completion("hi")):
            with self.assertLogs("digidara.channels", level="ERROR") as logs:
                answer_jobs_now([job], self.db)
        self.assertIn(job.conversation_id, "\n".join(logs.output))

    def test_dm_channels_look_up_the_senders_profile_name(self):
        agent = Agent(tenant_id=self.tenant.id, name="DM Bot", channel="messenger", tone="x", lead_capture_fields=LEAD_FIELDS)
        self.db.add(agent)
        self.db.flush()
        self.db.add(MessengerConnection(tenant_id=self.tenant.id, agent_id=agent.id, page_id="page-a", page_access_token=encrypt_token("tok"), page_name="P"))
        self.db.commit()
        job = messenger_inbound(self.db, "page-a", "psid-1", "hi")
        with patch("routers.messenger.send_messenger_text"), patch("routers.messenger.fetch_user_name", return_value="Ravi Kumar") as lookup, \
                fake_llm(completion("Hello Ravi!")):
            answer_jobs_now([job], self.db)
        lookup.assert_called_once()
        from models import Lead
        self.assertEqual("Ravi Kumar", self.db.scalar(select(Lead)).name)

    def test_profile_lookup_failure_never_blocks_the_reply(self):
        agent = Agent(tenant_id=self.tenant.id, name="DM Bot", channel="messenger", tone="x", lead_capture_fields=LEAD_FIELDS)
        self.db.add(agent)
        self.db.flush()
        self.db.add(MessengerConnection(tenant_id=self.tenant.id, agent_id=agent.id, page_id="page-a", page_access_token=encrypt_token("tok"), page_name="P"))
        self.db.commit()
        job = messenger_inbound(self.db, "page-a", "psid-2", "hi")
        with patch("routers.messenger.send_messenger_text") as send, patch("routers.messenger.fetch_user_name", side_effect=RuntimeError("no")), \
                fake_llm(completion("Hello!")):
            answer_jobs_now([job], self.db)
        send.assert_called_once()


class WebhookEndpointTests(unittest.TestCase):
    """Through the real FastAPI route: 200 immediately, reply produced by the background task."""

    def setUp(self):
        self.client = TestClient(app)
        self.phone_id = f"phone-{uuid.uuid4().hex[:8]}"
        self.visitor = f"9198{uuid.uuid4().int % 10**8:08d}"
        db = SessionLocal()
        try:
            tenant = Tenant(name="Webhook Co")
            db.add(tenant)
            db.flush()
            agent = Agent(tenant_id=tenant.id, name="WA Bot", channel="whatsapp", tone="friendly", lead_capture_fields=LEAD_FIELDS)
            db.add(agent)
            db.flush()
            db.add(WhatsAppConnection(
                tenant_id=tenant.id, agent_id=agent.id, phone_number_id=self.phone_id, waba_id="w",
                access_token=encrypt_token("token"), display_phone_number="+1",
            ))
            db.commit()
        finally:
            db.close()

    def _post(self, payload):
        """POST like Meta does, signing the body when an app secret is configured."""
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json"}
        secret = whatsapp_module.META_APP_SECRET
        if secret:
            headers["X-Hub-Signature-256"] = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return self.client.post("/webhooks/whatsapp", content=body, headers=headers)

    def _payload(self, text, mid=None):
        return {"entry": [{"changes": [{"value": {
            "metadata": {"phone_number_id": self.phone_id},
            "contacts": [{"wa_id": self.visitor, "profile": {"name": "Meera"}}],
            "messages": [{"id": mid or f"wamid.{uuid.uuid4().hex}", "from": self.visitor, "type": "text", "text": {"body": text}}],
        }}]}]}

    def test_webhook_returns_200_and_the_background_task_replies(self):
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Hello Meera!")):
            res = self._post(self._payload("hi there"))
        self.assertEqual(200, res.status_code)
        self.assertEqual({"status": "ok"}, res.json())
        send.assert_called_once()
        self.assertEqual(self.visitor, send.call_args.kwargs["to"])
        self.assertEqual("Hello Meera!", send.call_args.kwargs["text"])

    def test_redelivery_of_the_same_message_is_answered_once(self):
        payload = self._payload("hi", mid="wamid.same")
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Hello!")) as llm:
            self._post(payload)
            self._post(payload)
        self.assertEqual(1, llm.call_count)
        self.assertEqual(1, send.call_count)

    def test_stop_is_handled_by_the_webhook_and_never_reaches_the_ai(self):
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("no")) as llm:
            self._post(self._payload("STOP"))
        llm.assert_not_called()
        self.assertIn("unsubscribed", send.call_args.kwargs["text"].lower())

    def test_cancel_my_booking_is_answered_by_the_ai(self):
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("I can help with that cancellation.")) as llm:
            self._post(self._payload("cancel my booking"))
        llm.assert_called_once()
        self.assertEqual("I can help with that cancellation.", send.call_args.kwargs["text"])

    def test_unsigned_or_forged_calls_are_rejected_when_an_app_secret_is_configured(self):
        with patch.object(whatsapp_module, "META_APP_SECRET", "topsecret"),                 patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("x")) as llm:
            res = self.client.post("/webhooks/whatsapp", json=self._payload("hi"), headers={"X-Hub-Signature-256": "sha256=bad"})
        self.assertEqual(403, res.status_code)
        llm.assert_not_called()
        send.assert_not_called()

    def test_bad_payload_still_gets_a_200_so_meta_does_not_retry_forever(self):
        res = self._post({"entry": [{"changes": [{"value": "not-a-dict"}]}]})
        self.assertEqual(200, res.status_code)


if __name__ == "__main__":
    unittest.main()
