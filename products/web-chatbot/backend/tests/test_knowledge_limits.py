import io
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import select

import routers.knowledge as knowledge_module
from database import SessionLocal
from main import app
from models import Agent, KnowledgeChunk, PasswordResetToken, Tenant, User
from rate_limit import auth_limiter

_FAKE_VECTOR = [0.0] * 1536


def _fake_embed_texts(texts: list[str]) -> list[list[float]]:
    return [_FAKE_VECTOR for _ in texts]


class KnowledgeUploadLimitTests(unittest.TestCase):
    """See '[Reliability / Cost] Knowledge upload has no size, text, chunk,
    or embedding-work limits' -- these hit the real configured database
    (see test_session_revocation.py's docstring for why), so every created
    row is cleaned up in tearDown.
    """

    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        self.email = f"knowledge-limits-{uuid.uuid4().hex}@example.com"
        signup = self.client.post(
            "/api/auth/signup",
            json={"business_name": "Limits Co", "email": self.email, "password": "TestPassw0rd!"},
        )
        self.assertEqual(signup.status_code, 201)
        self.token = signup.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

        agent = self.client.post(
            "/api/agents",
            json={"name": "Test Agent", "channel": "website", "tone": "friendly"},
            headers=self.headers,
        )
        self.assertEqual(agent.status_code, 201)
        self.agent_id = agent.json()["id"]

    def tearDown(self):
        db = SessionLocal()
        try:
            user = db.scalar(select(User).where(User.email == self.email))
            if user is not None:
                tenant_id = user.tenant_id
                db.query(KnowledgeChunk).filter(KnowledgeChunk.tenant_id == tenant_id).delete()
                db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id).delete()
                db.query(Agent).filter(Agent.tenant_id == tenant_id).delete()
                db.delete(user)
                db.flush()
                db.query(Tenant).filter(Tenant.id == tenant_id).delete()
                db.commit()
        finally:
            db.close()

    def _upload(self, **kwargs):
        return self.client.post(
            f"/api/agents/{self.agent_id}/knowledge", headers=self.headers, **kwargs
        )

    def test_pasted_text_over_the_char_limit_is_rejected(self):
        too_long = "word " * (knowledge_module.MAX_TEXT_CHARS // 4)
        self.assertGreater(len(too_long), knowledge_module.MAX_TEXT_CHARS)
        resp = self._upload(data={"text": too_long})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("too long", resp.json()["detail"])

    def test_file_over_the_byte_limit_is_rejected(self):
        too_big = b"x" * (knowledge_module.MAX_FILE_BYTES + 1024)
        resp = self._upload(files={"file": ("notes.txt", io.BytesIO(too_big), "text/plain")})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("too large", resp.json()["detail"])

    def test_malformed_pdf_returns_a_clean_400_not_a_500(self):
        garbage = b"this is not a real pdf file, just garbage bytes" * 100
        resp = self._upload(files={"file": ("broken.pdf", io.BytesIO(garbage), "application/pdf")})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Could not read this PDF", resp.json()["detail"])

    def test_pdf_over_the_page_limit_is_rejected(self):
        from pypdf import PdfWriter

        writer = PdfWriter()
        for _ in range(3):
            writer.add_blank_page(width=72, height=72)
        buf = io.BytesIO()
        writer.write(buf)

        with patch("pdf_extract.MAX_PDF_PAGES", 2):
            resp = self._upload(files={"file": ("big.pdf", io.BytesIO(buf.getvalue()), "application/pdf")})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("pages", resp.json()["detail"])

    def test_chunk_count_over_the_per_upload_limit_is_rejected(self):
        # A few hundred words of unique short "words" so it chunks into more
        # pieces than a patched-low per-upload limit, without needing the
        # unwieldy amount of real text it'd take to trip this under the real
        # default limit (500 chunks) on its own.
        text = " ".join(f"word{i}" for i in range(500))
        with patch.object(knowledge_module, "MAX_CHUNKS_PER_UPLOAD", 1):
            resp = self._upload(data={"text": text})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("too large", resp.json()["detail"])

    def test_upload_within_limits_succeeds_and_persists_chunks(self):
        with patch("routers.knowledge.embed_texts", side_effect=_fake_embed_texts):
            resp = self._upload(data={"text": "Our support hours are 9am to 5pm, Monday through Friday."})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["chunks_created"], 1)

    def test_tenant_wide_chunk_cap_blocks_further_uploads(self):
        with patch("routers.knowledge.embed_texts", side_effect=_fake_embed_texts), \
                patch.object(knowledge_module, "MAX_CHUNKS_PER_TENANT", 1):
            first = self._upload(data={"text": "First short knowledge snippet for this agent.", "source_name": "first.txt"})
            self.assertEqual(first.status_code, 201)

            second = self._upload(data={"text": "Second short knowledge snippet for this agent.", "source_name": "second.txt"})
        self.assertEqual(second.status_code, 400)
        self.assertIn("limit", second.json()["detail"])


if __name__ == "__main__":
    unittest.main()
