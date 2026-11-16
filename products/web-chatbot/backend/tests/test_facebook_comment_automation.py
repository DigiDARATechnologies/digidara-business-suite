import os
import sys
import unittest
import unittest.mock
import uuid
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select

import comment_automation as ca
from crypto_utils import encrypt_token
from database import SessionLocal
from models import (
    Agent, Conversation, InstagramCommentEvent, InstagramCommentRule, Lead, Message, MessengerConnection,
    ProcessedWebhookEvent, Tenant,
)


class FacebookCommentAutomationTests(unittest.TestCase):
    """Facebook Page post comment -> public reply + private message. Meta calls are replaced by recorders;
    like the other DB tests this uses the configured database and removes everything it created."""

    def setUp(self):
        patcher = unittest.mock.patch.dict(os.environ, {"COMMENT_AUTOMATION_ENABLED": "1", "COMMENT_AUTOMATION_ALLOWED_EMAILS": ""})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.db = SessionLocal()
        self.page_id = f"pg{uuid.uuid4().hex[:12]}"
        tenant = Tenant(name="fb-comment-test")
        self.db.add(tenant)
        self.db.flush()
        agent = Agent(tenant_id=tenant.id, name="a", channel="messenger", tone="friendly")
        self.db.add(agent)
        self.db.flush()
        self.db.add(MessengerConnection(
            tenant_id=tenant.id, agent_id=agent.id, page_id=self.page_id, page_access_token=encrypt_token("tok"),
        ))
        self.db.commit()
        self.tenant_id, self.agent_id = tenant.id, agent.id
        self.calls: list[tuple] = []
        self._patch("reply_to_page_comment", lambda **kw: self.calls.append(("public", kw["text"])))
        self._patch("send_page_private_reply", lambda **kw: self.calls.append(("private", kw["text"])))
        self._patch("enqueue_lead", lambda *a, **k: None)
        self.comment_ids: list[str] = []

    def _patch(self, name, fn):
        original = getattr(ca, name)
        setattr(ca, name, fn)
        self.addCleanup(setattr, ca, name, original)

    def tearDown(self):
        db = self.db
        db.rollback()
        convs = list(db.scalars(select(Conversation.id).where(Conversation.tenant_id == self.tenant_id)))
        if convs:
            db.execute(delete(Message).where(Message.conversation_id.in_(convs)))
            db.execute(delete(Lead).where(Lead.conversation_id.in_(convs)))
            db.execute(delete(Conversation).where(Conversation.id.in_(convs)))
        db.execute(delete(InstagramCommentEvent).where(InstagramCommentEvent.tenant_id == self.tenant_id))
        db.execute(delete(InstagramCommentRule).where(InstagramCommentRule.tenant_id == self.tenant_id))
        db.execute(delete(MessengerConnection).where(MessengerConnection.tenant_id == self.tenant_id))
        db.execute(delete(Agent).where(Agent.tenant_id == self.tenant_id))
        db.execute(delete(Tenant).where(Tenant.id == self.tenant_id))
        if self.comment_ids:
            db.execute(delete(ProcessedWebhookEvent).where(
                ProcessedWebhookEvent.provider == "facebook_comment", ProcessedWebhookEvent.event_id.in_(self.comment_ids)))
        db.commit()
        db.close()

    def _rule(self, **kw) -> InstagramCommentRule:
        data = dict(
            tenant_id=self.tenant_id, agent_id=self.agent_id, name="Offer", media_id="post-1", keywords=["price", "info"],
            public_replies=["Check your inbox"], dm_text="Our offer: 20% off this week", require_follow=False,
        )
        data.update(kw)
        rule = InstagramCommentRule(**data)
        self.db.add(rule)
        self.db.commit()
        return rule

    def _change(self, text="price please", post="post-1", commenter="u1", parent=None, item="comment", verb="add") -> dict:
        cid = f"{post}_c{uuid.uuid4().hex[:10]}"
        self.comment_ids.append(cid)
        return {
            "item": item, "verb": verb, "comment_id": cid, "post_id": post, "parent_id": parent or post,
            "message": text, "from": {"id": commenter, "name": "Traveller"},
        }

    def test_comment_gets_public_reply_and_private_message(self):
        self._rule()
        event_id = ca.queue_facebook_comment(self.db, self.page_id, self._change("What is the price?"))
        self.assertIsNotNone(event_id)
        ca.process_comment_event(event_id, self.db)
        self.assertEqual(self.calls, [("public", "Check your inbox"), ("private", "Our offer: 20% off this week")])
        self.assertEqual(self.db.get(InstagramCommentEvent, event_id).status, "completed")
        conversation = self.db.scalar(select(Conversation).where(Conversation.tenant_id == self.tenant_id))
        self.assertEqual(conversation.channel, "messenger")
        texts = [m.text for m in self.db.scalars(select(Message).where(Message.tenant_id == self.tenant_id))]
        self.assertIn("Our offer: 20% off this week", texts)

    def test_other_posts_words_own_replies_and_edits_are_ignored(self):
        self._rule()
        q = lambda change: ca.queue_facebook_comment(self.db, self.page_id, change)  # noqa: E731
        self.assertIsNone(q(self._change("hello there")))
        self.assertIsNone(q(self._change("price", post="post-2")))
        self.assertIsNone(q(self._change("price", commenter=self.page_id)))
        self.assertIsNone(q(self._change("price", parent="post-1_c999")))
        self.assertIsNone(q(self._change("price", verb="edited")))
        self.assertIsNone(q(self._change("price", item="like")))

    def test_follow_gate_is_never_applied_on_facebook(self):
        self._rule(require_follow=True)
        event_id = ca.queue_facebook_comment(self.db, self.page_id, self._change("info"))
        ca.process_comment_event(event_id, self.db)
        self.assertEqual(self.calls[-1], ("private", "Our offer: 20% off this week"))
        self.assertEqual(self.db.get(InstagramCommentEvent, event_id).status, "completed")

    def test_switch_off_ignores_comments(self):
        self._rule()
        with unittest.mock.patch.dict(os.environ, {"COMMENT_AUTOMATION_ENABLED": "0", "COMMENT_AUTOMATION_ALLOWED_EMAILS": ""}):
            self.assertIsNone(ca.queue_facebook_comment(self.db, self.page_id, self._change("price")))

    def test_webhook_payload_routes_feed_changes(self):
        from routers import messenger as router_fb
        self._rule()
        actions: list[tuple] = []
        payload = {"entry": [{"id": self.page_id, "changes": [{"field": "feed", "value": self._change("price")}]}]}
        jobs = router_fb._process_webhook_payload(payload, self.db, actions)
        self.assertEqual(jobs, [])
        self.assertEqual([a[0] for a in actions], ["comment"])


if __name__ == "__main__":
    unittest.main()
