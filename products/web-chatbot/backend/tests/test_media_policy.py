"""Photos are read and other attachments get a fixed message, for the digidaratechnologies tenant only."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


import media_policy
from ai_client import ChatUsage
from channel_runtime import answer_jobs_now
from crypto_utils import encrypt_token
from database import Base
from fakes import completion, fake_llm
from media_download import MediaError
from models import Agent, InstagramConnection, Lead, Message, Tenant, TokenUsage, User, WhatsAppConnection
from routers.instagram import _process_and_reply as instagram_process
from routers.whatsapp import _handle_inbound_message as whatsapp_inbound

VISITOR = "919800000001"
POSTER = "A poster for a Python Full Stack course. Text on it: 'Fees Rs 15,000, batch starts 10 Nov'."


def wa(kind, mid="m1", **extra):
    base = {"id": mid, "from": VISITOR, "type": kind}
    if kind == "text":
        base["text"] = {"body": extra.pop("body", "hello")}
    base.update(extra)
    return base


def ig(attachment=None, text=None, mid="i1", ig_id="ig-main", visitor="ig-visitor"):
    message = {"mid": mid}
    if text:
        message["text"] = text
    if attachment:
        message["attachments"] = [attachment]
    return {"entry": [{"id": ig_id, "messaging": [{"sender": {"id": visitor}, "message": message}]}]}


class MediaPolicyTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.addCleanup(self.db.close)
        self.rule = self.add_tenant("DigiDARA", "digidaratechnologies@gmail.com", "phone-a", "ig-main")
        self.other = self.add_tenant("Other Brand", "owner@other.com", "phone-b", "ig-other")
        self.db.commit()

    def add_tenant(self, name, email, phone_id, ig_id):
        tenant = Tenant(name=name)
        self.db.add(tenant)
        self.db.flush()
        agent = Agent(tenant_id=tenant.id, name="Bot", channel="whatsapp", tone="friendly")
        self.db.add(agent)
        self.db.flush()
        self.db.add(User(tenant_id=tenant.id, email=email, password_hash="x"))
        self.db.add(WhatsAppConnection(tenant_id=tenant.id, agent_id=agent.id, phone_number_id=phone_id, waba_id="w",
                                       access_token=encrypt_token("wa-token"), display_phone_number="+1"))
        self.db.add(InstagramConnection(tenant_id=tenant.id, agent_id=agent.id, ig_account_id=ig_id,
                                        access_token=encrypt_token("ig-token"), ig_username=name))
        return tenant.id

    def messages(self, sender=None):
        rows = list(self.db.scalars(select(Message).order_by(Message.created_at, Message.id)))
        return [m.text for m in rows if sender is None or m.sender == sender]

    # ---- the policy itself
    def test_every_unreadable_kind_has_its_own_message(self):
        kinds = ["ig_reel", "share", "story_mention", "video", "audio", "file", "location"]
        self.assertEqual(len({media_policy.fixed_reply(k) for k in kinds}), 7)  # a different message for each
        self.assertEqual(media_policy.fixed_reply("reel"), media_policy.fixed_reply("ig_reel"))
        self.assertEqual(media_policy.fixed_reply("document"), media_policy.fixed_reply("file"))
        self.assertTrue(all(media_policy.treatment(k) == "reply" for k in kinds + ["document", "something-new"]))
        self.assertIn("can only read text and photos", media_policy.fixed_reply("something-new"))

    def test_photos_and_stickers_are_read_and_contacts_and_reactions_become_text(self):
        self.assertEqual({media_policy.treatment(k) for k in ("image", "sticker")}, {"image"})
        self.assertEqual({media_policy.treatment(k) for k in ("contacts", "reaction")}, {"text"})

    def test_contact_card_and_reaction_text(self):
        card = {"contacts": [{"name": {"formatted_name": "Asha Rao"}, "phones": [{"phone": "+91 98765 43210"}], "emails": [{"email": "asha@example.com"}], "org": {"company": "Rao Travels"}}]}
        text = media_policy.attachment_text("contacts", card)
        for part in ("Asha Rao", "+91 98765 43210", "asha@example.com", "Rao Travels", "not their own"):
            self.assertIn(part, text)
        self.assertIn("no readable details", media_policy.attachment_text("contacts", {"contacts": [{}]}))
        self.assertIn("👍", media_policy.attachment_text("reaction", {"reaction": {"emoji": "👍"}}))
        self.assertIsNone(media_policy.attachment_text("reaction", {"reaction": {"emoji": ""}}))

    def test_rule_applies_to_one_tenant_and_can_be_switched_off(self):
        self.assertTrue(media_policy.rule_applies(self.db, self.rule))
        self.assertFalse(media_policy.rule_applies(self.db, self.other))
        with patch.dict(os.environ, {"MEDIA_RULE_EMAIL": ""}):
            self.assertFalse(media_policy.rule_applies(self.db, self.rule))

    # ---- WhatsApp
    def test_whatsapp_photo_is_read_and_answered(self):
        job = whatsapp_inbound(self.db, "phone-a", wa("image", image={"id": "media-1", "caption": "is this course available?"}))
        self.assertEqual(self.messages(), [])  # stored only once it has been read
        with patch("routers.whatsapp.download_whatsapp_photo", return_value=(b"img", "image/jpeg")) as fetch, \
                patch("ai_client.describe_image", return_value=(POSTER, ChatUsage(900, 60))) as read, \
                patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Yes! The fees are Rs 15,000.")) as llm:
            answer_jobs_now([job], self.db)
        self.assertEqual(fetch.call_args.kwargs, {"media_id": "media-1", "access_token": "wa-token"})
        self.assertEqual(read.call_args.args[2], "is this course available?")
        send.assert_called_once()
        self.assertEqual(send.call_args.kwargs["text"], "Yes! The fees are Rs 15,000.")
        self.assertIn("What it shows", llm.call_args.args[0][-1]["content"])
        self.assertIn("Fees Rs 15,000", llm.call_args.args[0][-1]["content"])
        self.assertEqual(sum(u.input_tokens for u in self.db.scalars(select(TokenUsage))), 900 + 10)  # photo read + reply

    def test_whatsapp_photo_that_cannot_be_opened_still_gets_a_reply(self):
        job = whatsapp_inbound(self.db, "phone-a", wa("image", image={"id": "media-1"}))
        with patch("routers.whatsapp.download_whatsapp_photo", side_effect=MediaError("expired")), \
                patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Could you describe it in words?")) as llm:
            answer_jobs_now([job], self.db)
        send.assert_called_once()
        self.assertIn("could not be opened", llm.call_args.args[0][-1]["content"])

    def test_whatsapp_text_then_photo_is_one_reply_using_both(self):
        jobs = [whatsapp_inbound(self.db, "phone-a", wa("text", "t1", body="what is the fee?")),
                whatsapp_inbound(self.db, "phone-a", wa("image", "p1", image={"id": "media-1"}))]
        with patch("routers.whatsapp.download_whatsapp_photo", return_value=(b"img", "image/png")), \
                patch("ai_client.describe_image", return_value=(POSTER, ChatUsage(10, 5))), \
                patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Rs 15,000.")) as llm:
            results = answer_jobs_now(jobs, self.db)
        self.assertEqual(results, [None, "Rs 15,000."])
        llm.assert_called_once()
        history = " ".join(m["content"] for m in llm.call_args.args[0][1:])
        self.assertIn("what is the fee?", history)
        self.assertIn("Fees Rs 15,000", history)
        send.assert_called_once()

    def test_whatsapp_other_attachments_get_a_different_fixed_message_and_no_ai(self):
        sent = {}
        for i, kind in enumerate(["video", "audio", "document", "location"]):
            with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("never")) as llm:
                self.assertIsNone(whatsapp_inbound(self.db, "phone-a", wa(kind, f"k{i}")))
            llm.assert_not_called()
            send.assert_called_once()
            sent[kind] = send.call_args.kwargs["text"]
            self.assertEqual(sent[kind], media_policy.fixed_reply(kind))
        self.assertEqual(len(set(sent.values())), 4)
        self.assertEqual(len(self.messages("agent")), 4)

    def test_whatsapp_same_kind_twice_in_a_row_is_answered_once(self):
        with patch("routers.whatsapp.send_whatsapp_text") as send:
            whatsapp_inbound(self.db, "phone-a", wa("video", "v1"))
            whatsapp_inbound(self.db, "phone-a", wa("video", "v2"))
        send.assert_called_once()

    def test_whatsapp_sticker_is_read_like_a_photo(self):
        job = whatsapp_inbound(self.db, "phone-a", wa("sticker", sticker={"id": "stk-1"}))
        with patch("routers.whatsapp.download_whatsapp_photo", return_value=(b"webp", "image/webp")) as fetch, \
                patch("ai_client.describe_image", return_value=("A thumbs-up sticker meaning yes.", ChatUsage(80, 12))) as read, \
                patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Great, I'll send the details!")) as llm:
            answer_jobs_now([job], self.db)
        self.assertEqual(fetch.call_args.kwargs["media_id"], "stk-1")
        self.assertEqual(read.call_args.kwargs["kind"], "sticker")
        self.assertIn("a sticker. What it shows: A thumbs-up sticker", llm.call_args.args[0][-1]["content"])
        send.assert_called_once()

    def test_whatsapp_contact_card_is_understood_not_refused(self):
        card = {"contacts": [{"name": {"formatted_name": "Asha Rao"}, "phones": [{"phone": "+91 98765 43210"}]}]}
        job = whatsapp_inbound(self.db, "phone-a", wa("contacts", contacts=card["contacts"]))
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Thanks! Should we contact Asha?")) as llm:
            answer_jobs_now([job], self.db)
        history = llm.call_args.args[0][-1]["content"]
        self.assertIn("Asha Rao", history)
        self.assertIn("+91 98765 43210", history)
        self.assertEqual(send.call_args.kwargs["text"], "Thanks! Should we contact Asha?")  # the AI's answer, not a fixed message

    def test_whatsapp_emoji_reaction_is_answered(self):
        job = whatsapp_inbound(self.db, "phone-a", wa("reaction", reaction={"message_id": "wamid.x", "emoji": "👍"}))
        self.assertIsNotNone(job)
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Great! Sending them now.")) as llm:
            answer_jobs_now([job], self.db)
        self.assertIn("👍", llm.call_args.args[0][-1]["content"])
        send.assert_called_once()

    def test_whatsapp_reaction_taken_back_gets_nothing(self):
        with patch("routers.whatsapp.send_whatsapp_text") as send:
            self.assertIsNone(whatsapp_inbound(self.db, "phone-a", wa("reaction", reaction={"message_id": "wamid.x", "emoji": ""})))
        send.assert_not_called()
        self.assertEqual(self.messages(), [])

    def test_whatsapp_reaction_for_other_tenants_is_still_ignored(self):
        self.assertIsNone(whatsapp_inbound(self.db, "phone-b", wa("reaction", reaction={"emoji": "👍"})))
        self.assertEqual(self.messages(), [])
        self.assertEqual(list(self.db.scalars(select(Lead))), [])

    def test_whatsapp_other_tenants_keep_the_old_behaviour(self):
        job = whatsapp_inbound(self.db, "phone-b", wa("video"))
        self.assertIsNotNone(job)  # still goes to the AI, as before
        self.assertIn("which you cannot read", self.messages("visitor")[0])

    def test_whatsapp_plain_text_is_unchanged_for_the_rule_tenant(self):
        job = whatsapp_inbound(self.db, "phone-a", wa("text", body="hello"))
        with patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Hi there")):
            answer_jobs_now([job], self.db)
        send.assert_called_once()

    # ---- Instagram
    def test_instagram_photo_is_read_and_answered(self):
        payload = ig({"type": "image", "payload": {"url": "https://scontent.cdninstagram.com/p.jpg"}})
        with patch("routers.instagram.download_instagram_image", return_value=(b"img", "image/jpeg")) as fetch, \
                patch("ai_client.describe_image", return_value=(POSTER, ChatUsage(500, 40))), \
                patch("routers.instagram.send_instagram_text") as send, fake_llm(completion("Yes, fees are Rs 15,000.")) as llm:
            instagram_process(payload, self.db)
        fetch.assert_called_once_with("https://scontent.cdninstagram.com/p.jpg")
        self.assertEqual(send.call_args.kwargs["text"], "Yes, fees are Rs 15,000.")
        self.assertIn("Fees Rs 15,000", llm.call_args.args[0][-1]["content"])

    def test_instagram_sticker_is_read_as_a_sticker(self):
        payload = ig({"type": "image", "payload": {"url": "https://scontent.cdninstagram.com/s.png", "sticker_id": 369239263222822}})
        with patch("routers.instagram.download_instagram_image", return_value=(b"png", "image/png")), \
                patch("ai_client.describe_image", return_value=("A heart sticker.", ChatUsage(50, 8))) as read, \
                patch("routers.instagram.send_instagram_text") as send, fake_llm(completion("Aww, thank you!")) as llm:
            instagram_process(payload, self.db)
        self.assertEqual(read.call_args.kwargs["kind"], "sticker")
        self.assertIn("a sticker. What it shows", llm.call_args.args[0][-1]["content"])
        send.assert_called_once()

    def test_instagram_photo_link_outside_meta_is_never_fetched(self):
        payload = ig({"type": "image", "payload": {"url": "https://evil.example.com/p.jpg"}})
        with patch("media_download.httpx.stream") as http, patch("routers.instagram.send_instagram_text") as send, \
                fake_llm(completion("Could you describe it?")) as llm:
            instagram_process(payload, self.db)
        http.assert_not_called()
        self.assertIn("could not be opened", llm.call_args.args[0][-1]["content"])
        send.assert_called_once()

    def test_instagram_reels_posts_and_videos_get_their_own_fixed_message(self):
        sent = {}
        for i, kind in enumerate(["ig_reel", "share", "video", "audio", "file"]):
            payload = ig({"type": kind, "payload": {"url": "https://scontent.cdninstagram.com/x"}}, mid=f"r{i}", visitor=f"v{i}")
            with patch("routers.instagram.send_instagram_text") as send, fake_llm(completion("never")) as llm:
                instagram_process(payload, self.db)
            llm.assert_not_called()
            send.assert_called_once()
            sent[kind] = send.call_args.kwargs["text"]
            self.assertEqual(sent[kind], media_policy.fixed_reply(kind))
        self.assertEqual(len(set(sent.values())), 5)

    def test_instagram_repeated_reel_is_answered_once(self):
        with patch("routers.instagram.send_instagram_text") as send:
            instagram_process(ig({"type": "ig_reel", "payload": {}}, mid="a"), self.db)
            instagram_process(ig({"type": "ig_reel", "payload": {}}, mid="b"), self.db)
        send.assert_called_once()

    def test_instagram_other_tenants_keep_the_old_behaviour(self):
        payload = ig({"type": "ig_reel", "payload": {}}, ig_id="ig-other")
        with patch("routers.instagram.send_instagram_text") as send, fake_llm(completion("Please type your question.")) as llm:
            instagram_process(payload, self.db)
        llm.assert_called_once()
        self.assertEqual(send.call_args.kwargs["text"], "Please type your question.")
        self.assertIn("ig_reel", llm.call_args.args[0][-1]["content"])

    def test_instagram_plain_text_is_unchanged_for_the_rule_tenant(self):
        with patch("routers.instagram.send_instagram_text") as send, fake_llm(completion("Hello!")):
            instagram_process(ig(text="hi"), self.db)
        self.assertEqual(send.call_args.kwargs["text"], "Hello!")

    def test_a_lead_is_still_created_for_people_who_send_a_reel(self):
        with patch("routers.instagram.send_instagram_text"):
            instagram_process(ig({"type": "ig_reel", "payload": {}}), self.db)
        self.assertEqual(len(list(self.db.scalars(select(Lead)))), 1)


if __name__ == "__main__":
    unittest.main()
