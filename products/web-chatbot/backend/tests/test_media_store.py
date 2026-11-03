"""Pictures customers send are kept, shown in the Conversations page, isolated per tenant, and deleted with the lead."""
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
from sqlalchemy import select

import media_policy
from ai_client import ChatUsage
from channel_runtime import answer_jobs_now
from crypto_utils import encrypt_token
from database import SessionLocal
from fakes import completion, fake_llm
from main import app
from media_download import MediaError
from media_store import MessageMedia
from models import Agent, Lead, Message, WhatsAppConnection
from rate_limit import auth_limiter
from routers.whatsapp import _handle_inbound_message as whatsapp_inbound

PNG = b"\x89PNG\r\n\x1a\n" + b"fake-image-bytes" * 20


class MediaStoreTests(unittest.TestCase):
    def signup(self, name):
        email = f"ms-{uuid.uuid4().hex}@example.com"
        res = self.client.post("/api/auth/signup", json={"business_name": name, "email": email, "password": "Passw0rd!x"})
        headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
        tenant_id = self.client.get("/api/auth/tenant", headers=headers).json()["id"]
        return headers, tenant_id, email

    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        self.h1, self.t1, email1 = self.signup("Photo Shop")
        self.h2, self.t2, _ = self.signup("Other Shop")
        env = patch.dict(os.environ, {"MEDIA_RULE_EMAIL": email1})
        env.start()
        self.addCleanup(env.stop)
        with SessionLocal() as db:
            agent = Agent(tenant_id=self.t1, name="Bot", channel="whatsapp", tone="friendly")
            db.add(agent)
            db.flush()
            self.phone_id = f"phone-{uuid.uuid4().hex[:6]}"
            db.add(WhatsAppConnection(tenant_id=self.t1, agent_id=agent.id, phone_number_id=self.phone_id, waba_id="w",
                                      access_token=encrypt_token("tok"), display_phone_number="+1"))
            db.commit()

    def send(self, kind="image", mid="m1", **extra):
        message = {"id": mid, "from": "919800000001", "type": kind, **extra}
        with SessionLocal() as db:
            job = whatsapp_inbound(db, self.phone_id, message)
            if job is not None:
                with patch("routers.whatsapp.send_whatsapp_text"), fake_llm(completion("Thanks!")):
                    answer_jobs_now([job], db)

    def send_photo(self, fetch=None, **kw):
        fetch = fetch or (lambda **_: (PNG, "image/png"))
        with patch("routers.whatsapp.download_whatsapp_photo", side_effect=fetch), \
                patch("ai_client.describe_image", return_value=("A course poster.", ChatUsage(10, 5))):
            self.send("image", image={"id": "media-1", "caption": "fees?"}, **kw)

    def conversation_id(self):
        return self.client.get("/api/conversations", headers=self.h1).json()["items"][0]["id"]

    def test_photo_is_saved_and_shown_in_the_conversation(self):
        self.send_photo()
        with SessionLocal() as db:
            rows = list(db.scalars(select(MessageMedia).where(MessageMedia.tenant_id == self.t1)))
            self.assertEqual(len(rows), 1)
            self.assertEqual((rows[0].tenant_id, rows[0].kind, rows[0].mime, rows[0].size, rows[0].data), (self.t1, "image", "image/png", len(PNG), PNG))
            message = db.get(Message, rows[0].message_id)
            self.assertIn("What it shows: A course poster.", message.text)
        detail = self.client.get(f"/api/conversations/{self.conversation_id()}", headers=self.h1).json()
        with_media = [m for m in detail["messages"] if m["media"]]
        self.assertEqual(len(with_media), 1)
        self.assertEqual(with_media[0]["media"][0], {"id": rows[0].id, "kind": "image", "mime": "image/png"})
        self.assertEqual([m["media"] for m in detail["messages"] if m["sender"] == "agent"], [[]])

    def test_the_owner_can_download_it_and_nobody_else_can(self):
        self.send_photo()
        with SessionLocal() as db:
            media_id = db.scalar(select(MessageMedia.id).where(MessageMedia.tenant_id == self.t1))
        ok = self.client.get(f"/api/conversations/media/{media_id}", headers=self.h1)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.content, PNG)
        self.assertEqual(ok.headers["content-type"], "image/png")
        self.assertEqual(ok.headers["x-content-type-options"], "nosniff")
        self.assertEqual(self.client.get(f"/api/conversations/media/{media_id}", headers=self.h2).status_code, 404)
        self.assertEqual(self.client.get(f"/api/conversations/media/{media_id}").status_code, 401)
        self.assertEqual(self.client.get("/api/conversations/media/does-not-exist", headers=self.h1).status_code, 404)

    def test_the_picture_is_kept_even_when_the_ai_cannot_describe_it(self):
        with patch("routers.whatsapp.download_whatsapp_photo", return_value=(PNG, "image/png")), \
                patch("ai_client.describe_image", side_effect=RuntimeError("model down")):
            self.send("image", image={"id": "media-1"})
        with SessionLocal() as db:
            self.assertEqual(len(list(db.scalars(select(MessageMedia).where(MessageMedia.tenant_id == self.t1)))), 1)
            self.assertTrue(any("could not be opened" in m.text for m in db.scalars(select(Message).where(Message.tenant_id == self.t1))))

    def test_a_photo_that_cannot_be_fetched_stores_no_picture(self):
        with patch("routers.whatsapp.download_whatsapp_photo", side_effect=MediaError("expired")):
            self.send("image", image={"id": "media-1"})
        with SessionLocal() as db:
            self.assertEqual(list(db.scalars(select(MessageMedia).where(MessageMedia.tenant_id == self.t1))), [])

    def test_if_the_picture_cannot_be_stored_the_message_and_the_reply_still_go_through(self):
        class Broken:
            def __init__(self, **_):
                raise RuntimeError("database refused the picture")

        with patch("channel_runtime.MessageMedia", Broken),                 patch("routers.whatsapp.download_whatsapp_photo", return_value=(PNG, "image/png")),                 patch("ai_client.describe_image", return_value=("A poster.", ChatUsage(1, 1))),                 patch("routers.whatsapp.send_whatsapp_text") as send, fake_llm(completion("Thanks!")):
            message = {"id": "m9", "from": "919800000001", "type": "image", "image": {"id": "media-9"}}
            with SessionLocal() as db:
                answer_jobs_now([whatsapp_inbound(db, self.phone_id, message)], db)
        send.assert_called_once()
        with SessionLocal() as db:
            self.assertEqual(list(db.scalars(select(MessageMedia).where(MessageMedia.tenant_id == self.t1))), [])
            texts = [m.text for m in db.scalars(select(Message).where(Message.tenant_id == self.t1)) if m.sender == "visitor"]
        self.assertTrue(any("What it shows: A poster." in t for t in texts))

    def test_sticker_is_saved_as_a_sticker(self):
        with patch("routers.whatsapp.download_whatsapp_photo", return_value=(b"RIFFwebp", "image/webp")), \
                patch("ai_client.describe_image", return_value=("A thumbs-up.", ChatUsage(1, 1))):
            self.send("sticker", sticker={"id": "stk"})
        with SessionLocal() as db:
            self.assertEqual([r.kind for r in db.scalars(select(MessageMedia).where(MessageMedia.tenant_id == self.t1))], ["sticker"])

    def test_deleting_the_lead_deletes_its_pictures(self):
        self.send_photo()
        with SessionLocal() as db:
            lead_id = db.scalar(select(Lead.id).where(Lead.tenant_id == self.t1))
        self.assertEqual(self.client.delete(f"/api/leads/{lead_id}", headers=self.h1).status_code, 204)
        with SessionLocal() as db:
            self.assertEqual(list(db.scalars(select(MessageMedia).where(MessageMedia.tenant_id == self.t1))), [])

    def test_rich_markers_for_reels_locations_and_files(self):
        self.assertEqual(
            media_policy.rich_marker("ig_reel", {"payload": {"url": "https://scontent.cdninstagram.com/a.mp4"}}),
            "[The visitor sent a reel, which you cannot read. Link: https://scontent.cdninstagram.com/a.mp4]",
        )
        self.assertNotIn("Link", media_policy.rich_marker("ig_reel", {"payload": {"url": "javascript:alert(1)"}}))
        self.assertIn("(13.082700, 80.270700)", media_policy.rich_marker("location", {"location": {"latitude": 13.0827, "longitude": 80.2707, "name": "Chennai"}}))
        self.assertIn("(fees.pdf)", media_policy.rich_marker("document", {"document": {"filename": "fees.pdf"}}))
        self.assertIsNone(media_policy.rich_marker("location", {"location": {}}))

    def test_a_shared_location_is_stored_with_its_coordinates(self):
        self.send("location", location={"latitude": 13.0827, "longitude": 80.2707, "name": "Chennai Central"})
        with SessionLocal() as db:
            texts = [m.text for m in db.scalars(select(Message).where(Message.tenant_id == self.t1)) if m.sender == "visitor"]
        self.assertEqual(texts, ["[The visitor shared a location: Chennai Central (13.082700, 80.270700).]"])


if __name__ == "__main__":
    unittest.main()
