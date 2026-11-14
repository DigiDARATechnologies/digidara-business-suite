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
    Agent, Conversation, InstagramCommentEvent, InstagramCommentRule, InstagramConnection, Lead, Message,
    ProcessedWebhookEvent, Tenant, User,
)


class CommentAutomationTests(unittest.TestCase):
    """Comment -> public reply + private DM -> follow-gate -> details. Meta calls are replaced by recorders;
    like the other DB tests this uses the configured database and removes everything it created."""

    def setUp(self):
        patcher = unittest.mock.patch.dict(os.environ, {"COMMENT_AUTOMATION_ENABLED": "1", "COMMENT_AUTOMATION_ALLOWED_EMAILS": ""})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.db = SessionLocal()
        self.ig_id = f"ig{uuid.uuid4().hex[:12]}"
        tenant = Tenant(name="comment-test")
        self.db.add(tenant)
        self.db.flush()
        agent = Agent(tenant_id=tenant.id, name="a", channel="instagram", tone="friendly")
        self.db.add(agent)
        self.db.flush()
        self.db.add(InstagramConnection(
            tenant_id=tenant.id, agent_id=agent.id, ig_account_id=self.ig_id, access_token=encrypt_token("tok"),
        ))
        self.db.commit()
        self.tenant_id, self.agent_id = tenant.id, agent.id
        self.calls: list[tuple] = []
        self.following: bool | None = False
        self._patch("reply_to_comment", lambda **kw: self.calls.append(("public", kw["text"])))
        self._patch("send_private_reply", lambda **kw: self.calls.append(("private", kw["text"], kw.get("button_label"))))
        self._patch("send_instagram_text", lambda **kw: self.calls.append(("dm", kw["text"])))
        self._patch("send_instagram_text_with_button", lambda **kw: self.calls.append(("dm_button", kw["text"])))
        self._patch("fetch_follow_status", lambda igsid, token: self.following)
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
        db.execute(delete(InstagramConnection).where(InstagramConnection.tenant_id == self.tenant_id))
        db.execute(delete(Agent).where(Agent.tenant_id == self.tenant_id))
        db.execute(delete(Tenant).where(Tenant.id == self.tenant_id))
        if self.comment_ids:
            db.execute(delete(ProcessedWebhookEvent).where(
                ProcessedWebhookEvent.provider == "instagram_comment", ProcessedWebhookEvent.event_id.in_(self.comment_ids)))
        db.commit()
        db.close()

    def _rule(self, **kw) -> InstagramCommentRule:
        data = dict(
            tenant_id=self.tenant_id, agent_id=self.agent_id, name="Goa", media_id="m-goa", keywords=["goa", "info"],
            public_replies=["Check your DM"], dm_text="Goa 4N/5D package: Rs 18,000", require_follow=False,
            follow_prompt="Follow first", not_following_text="Not following yet", button_label="I'm following",
        )
        data.update(kw)
        rule = InstagramCommentRule(**data)
        self.db.add(rule)
        self.db.commit()
        return rule

    def _comment(self, text="goa please", media="m-goa", commenter="u1", parent=None) -> dict:
        cid = f"c{uuid.uuid4().hex[:12]}"
        self.comment_ids.append(cid)
        value = {"id": cid, "text": text, "from": {"id": commenter, "username": "traveller"}, "media": {"id": media}}
        if parent:
            value["parent_id"] = parent
        return value

    def test_matching_comment_gets_public_reply_and_details_dm(self):
        self._rule()
        event_id = ca.queue_comment(self.db, self.ig_id, self._comment("Goa price?"))
        self.assertIsNotNone(event_id)
        ca.process_comment_event(event_id, self.db)
        self.assertEqual(self.calls, [("public", "Check your DM"), ("private", "Goa 4N/5D package: Rs 18,000", None)])
        self.assertEqual(self.db.get(InstagramCommentEvent, event_id).status, "completed")
        texts = [m.text for m in self.db.scalars(select(Message).where(Message.tenant_id == self.tenant_id))]
        self.assertIn("Goa 4N/5D package: Rs 18,000", texts)  # the AI sees what was promised on later DMs

    def test_other_reel_other_words_own_and_reply_comments_are_ignored(self):
        self._rule()
        self.assertIsNone(ca.queue_comment(self.db, self.ig_id, self._comment("nice video", media="m-goa")))
        self.assertIsNone(ca.queue_comment(self.db, self.ig_id, self._comment("goa", media="m-kerala")))
        self.assertIsNone(ca.queue_comment(self.db, self.ig_id, self._comment("goa", commenter=self.ig_id)))
        self.assertIsNone(ca.queue_comment(self.db, self.ig_id, self._comment("goa", parent="c0")))

    def test_specific_reel_rule_beats_all_reels_rule_and_same_person_is_not_repeated(self):
        self._rule(name="all", media_id=None, keywords=[], dm_text="generic")
        specific = self._rule()
        value = self._comment("goa")
        event_id = ca.queue_comment(self.db, self.ig_id, value)
        self.assertEqual(self.db.get(InstagramCommentEvent, event_id).rule_id, specific.id)
        self.assertIsNone(ca.queue_comment(self.db, self.ig_id, self._comment("goa")))  # same person, same rule, <24h

    def test_follow_gate_blocks_until_following_then_sends_details(self):
        self._rule(require_follow=True)
        event_id = ca.queue_comment(self.db, self.ig_id, self._comment("goa"))
        ca.process_comment_event(event_id, self.db)
        self.assertEqual(self.calls[-1], ("private", "Follow first", "I'm following"))
        self.assertEqual(self.db.get(InstagramCommentEvent, event_id).status, "waiting_follow")
        self.assertEqual(ca.find_waiting_event(self.db, self.tenant_id, self.agent_id, "u1"), event_id)

        self.following = False
        ca.process_follow_check(event_id, "u1", "I'm following", self.db)
        self.assertEqual(self.calls[-1], ("dm_button", "Not following yet"))
        self.assertEqual(self.db.get(InstagramCommentEvent, event_id).status, "waiting_follow")
        self.assertNotIn(("dm", "Goa 4N/5D package: Rs 18,000"), self.calls)

        self.following = True
        ca.process_follow_check(event_id, "u1", "done", self.db)
        self.assertEqual(self.calls[-1], ("dm", "Goa 4N/5D package: Rs 18,000"))
        self.assertEqual(self.db.get(InstagramCommentEvent, event_id).status, "unlocked")
        self.assertIsNone(ca.find_waiting_event(self.db, self.tenant_id, self.agent_id, "u1"))

    def test_gate_gives_up_after_three_unfollowed_checks(self):
        self._rule(require_follow=True)
        event_id = ca.queue_comment(self.db, self.ig_id, self._comment("goa"))
        ca.process_comment_event(event_id, self.db)
        for _ in range(ca.MAX_FOLLOW_CHECKS):
            ca.process_follow_check(event_id, "u1", "tap", self.db)
        self.assertEqual(self.db.get(InstagramCommentEvent, event_id).status, "gave_up")

    def test_follow_status_unknown_is_treated_as_not_following(self):
        self._rule(require_follow=True)
        event_id = ca.queue_comment(self.db, self.ig_id, self._comment("goa"))
        ca.process_comment_event(event_id, self.db)
        self.following = None
        ca.process_follow_check(event_id, "u1", "tap", self.db)
        self.assertNotIn(("dm", "Goa 4N/5D package: Rs 18,000"), self.calls)

    def test_webhook_payloads_route_comments_and_gate_taps_not_ai(self):
        from routers import instagram as router_ig
        self._rule(require_follow=True)
        value = self._comment("goa")
        actions: list[tuple] = []
        jobs = router_ig._process_webhook_payload(
            {"entry": [{"id": self.ig_id, "changes": [{"field": "comments", "value": value}]}]}, self.db, actions)
        self.assertEqual(jobs, [])
        self.assertEqual([a[0] for a in actions], ["comment"])
        ca.process_comment_event(actions[0][1], self.db)

        tap = {"entry": [{"id": self.ig_id, "messaging": [{
            "sender": {"id": "u1"}, "message": {"mid": f"mid{uuid.uuid4().hex}", "text": "I'm following",
            "quick_reply": {"payload": f"cmtgate:{actions[0][1]}"}}}]}]}
        self.comment_ids.append(tap["entry"][0]["messaging"][0]["message"]["mid"])
        actions2: list[tuple] = []
        jobs = router_ig._process_webhook_payload(tap, self.db, actions2)
        self.assertEqual(jobs, [])  # no AI reply job: the tap is the gate answer
        self.assertEqual(actions2, [("gate", actions[0][1], "u1", "I'm following")])

    def test_switch_off_ignores_comments_unless_owner_is_a_listed_tester(self):
        self._rule()
        with unittest.mock.patch.dict(os.environ, {"COMMENT_AUTOMATION_ENABLED": "0", "COMMENT_AUTOMATION_ALLOWED_EMAILS": ""}):
            self.assertFalse(ca.is_enabled_for_email("anyone@example.com"))
            self.assertIsNone(ca.queue_comment(self.db, self.ig_id, self._comment("goa")))
        email = f"tester-{uuid.uuid4().hex[:8]}@example.com"
        self.db.add(User(tenant_id=self.tenant_id, email=email, password_hash="x"))
        self.db.commit()
        try:
            with unittest.mock.patch.dict(os.environ, {"COMMENT_AUTOMATION_ENABLED": "0", "COMMENT_AUTOMATION_ALLOWED_EMAILS": email.upper()}):
                self.assertTrue(ca.is_enabled_for_email(email))
                self.assertIsNotNone(ca.queue_comment(self.db, self.ig_id, self._comment("goa")))
        finally:
            self.db.execute(delete(InstagramCommentEvent).where(InstagramCommentEvent.tenant_id == self.tenant_id))
            self.db.execute(delete(User).where(User.email == email))
            self.db.commit()


if __name__ == "__main__":
    unittest.main()
