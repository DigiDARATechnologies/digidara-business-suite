"""Knowledge API: replace-on-reupload, stored source text, shared ("all channels") sources,
reindexing, starter questions, tenant isolation."""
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

import knowledge_service
from ai_client import ChatUsage
from database import SessionLocal
from fakes import fake_embed
from main import app
from models import Agent, KnowledgeChunk, KnowledgeSource
from rate_limit import auth_limiter

ORIGIN = {"Origin": "http://localhost:3000"}
DOC_V1 = "1. SHIPPING\n\nWe ship in 2 days. Free above Rs. 500 order value for all customers nationwide."
DOC_V2 = "1. SHIPPING\n\nWe ship in 5 days.\n\n2. RETURNS\n\nReturns accepted within 30 days of delivery for unused items."


class KnowledgeApiBase(unittest.TestCase):
    def setUp(self):
        auth_limiter._buckets.clear()
        self.client = TestClient(app)
        self.a_headers, self.a_tenant = self._signup("A")
        self.b_headers, self.b_tenant = self._signup("B")
        self.web = self._agent(self.a_headers, "website")
        self.wa = self._agent(self.a_headers, "whatsapp")
        self.b_web = self._agent(self.b_headers, "website")
        patches = [
            patch("routers.knowledge.embed_texts", side_effect=fake_embed),
            patch("knowledge_ingest.embed_texts", side_effect=fake_embed),
            patch("knowledge_ingest.generate_starter_questions", return_value=(["Q1?", "Q2?", "Q3?"], ChatUsage(5, 5))),
        ]
        self.started = [p.start() for p in patches]
        self.starter = self.started[2]
        for p in patches:
            self.addCleanup(p.stop)

    def _signup(self, name):
        email = f"kapi-{name}-{uuid.uuid4().hex}@example.com"
        auth = self.client.post("/api/auth/signup", json={"business_name": f"{name} Co", "email": email, "password": "Passw0rd!x"}).json()
        return {"Authorization": f"Bearer {auth['access_token']}"}, auth["tenant_id"]

    def _agent(self, headers, channel):
        res = self.client.post("/api/agents", json={"name": f"{channel} bot", "channel": channel, "tone": "x"}, headers=headers)
        return res.json()["id"]

    def upload(self, agent_id, text, name="doc.txt", headers=None, **form):
        return self.client.post(
            f"/api/agents/{agent_id}/knowledge", headers=headers or self.a_headers,
            data={"text": text, "source_name": name, **{k: str(v).lower() if isinstance(v, bool) else v for k, v in form.items()}},
        )

    def sources(self, agent_id, headers=None):
        return self.client.get(f"/api/agents/{agent_id}/knowledge", headers=headers or self.a_headers).json()

    def chunks(self, agent_id, name=None):
        db = SessionLocal()
        try:
            q = select(KnowledgeChunk).where(KnowledgeChunk.agent_id == agent_id)
            if name:
                q = q.where(KnowledgeChunk.source_name == name)
            return list(db.scalars(q.order_by(KnowledgeChunk.chunk_index)))
        finally:
            db.close()


class ReplaceAndOrderTests(KnowledgeApiBase):
    def test_reuploading_a_source_replaces_it_instead_of_duplicating(self):
        first = self.upload(self.web, DOC_V1)
        self.assertEqual(201, first.status_code)
        self.assertFalse(first.json()["replaced"])
        second = self.upload(self.web, DOC_V2)
        self.assertEqual(201, second.status_code)
        self.assertTrue(second.json()["replaced"])
        texts = " ".join(c.text for c in self.chunks(self.web, "doc.txt"))
        self.assertIn("5 days", texts)
        self.assertNotIn("2 days", texts)
        self.assertEqual(1, len(self.sources(self.web)))

    def test_chunks_record_their_order_and_carry_headings_and_the_source_text_is_kept(self):
        self.upload(self.web, DOC_V2)
        chunks = self.chunks(self.web, "doc.txt")
        self.assertEqual(list(range(len(chunks))), [c.chunk_index for c in chunks])
        self.assertTrue(chunks[0].text.startswith("1. SHIPPING"))
        db = SessionLocal()
        try:
            source = db.scalar(select(KnowledgeSource).where(KnowledgeSource.agent_id == self.web))
            self.assertEqual(DOC_V2, source.text)
        finally:
            db.close()

    def test_replacing_at_the_tenant_cap_is_allowed_adding_a_new_source_is_not(self):
        import routers.knowledge as knowledge_module
        self.upload(self.web, DOC_V1, "a.txt")
        used = len(self.chunks(self.web))
        with patch.object(knowledge_module, "MAX_CHUNKS_PER_TENANT", used):
            self.assertEqual(201, self.upload(self.web, DOC_V1, "a.txt").status_code)  # same source: swaps in place
            self.assertEqual(400, self.upload(self.web, DOC_V1, "b.txt").status_code)

    def test_delete_removes_chunks_and_the_stored_text(self):
        self.upload(self.web, DOC_V1)
        self.assertEqual(204, self.client.delete(f"/api/agents/{self.web}/knowledge/doc.txt", headers=self.a_headers).status_code)
        self.assertEqual([], self.chunks(self.web))
        db = SessionLocal()
        try:
            self.assertIsNone(db.scalar(select(KnowledgeSource).where(KnowledgeSource.agent_id == self.web)))
        finally:
            db.close()


class SharedKnowledgeTests(KnowledgeApiBase):
    def test_a_source_is_private_to_its_agent_until_shared(self):
        self.upload(self.web, DOC_V1, "policies.txt")
        self.assertEqual([], self.sources(self.wa))
        res = self.client.patch(f"/api/agents/{self.web}/knowledge/policies.txt", json={"is_shared": True}, headers=self.a_headers)
        self.assertEqual(200, res.status_code)
        self.assertTrue(res.json()["is_shared"])
        listed = self.sources(self.wa)
        self.assertEqual(1, len(listed))
        self.assertEqual(("policies.txt", True, False, "website"), (listed[0]["source_name"], listed[0]["is_shared"], listed[0]["owned"], listed[0]["origin_channel"]))
        self.assertTrue(self.sources(self.web)[0]["owned"])

    def test_shared_knowledge_reaches_the_other_agent_and_can_be_unshared(self):
        self.upload(self.web, DOC_V1, "policies.txt", is_shared=True)
        db = SessionLocal()
        try:
            wa_agent = db.get(Agent, self.wa)
            self.assertIn("We ship in 2 days", " ".join(c.text for c in knowledge_service.load_chunks(db, wa_agent)))
        finally:
            db.close()
        self.client.patch(f"/api/agents/{self.web}/knowledge/policies.txt", json={"is_shared": False}, headers=self.a_headers)
        db = SessionLocal()
        try:
            self.assertEqual([], knowledge_service.load_chunks(db, db.get(Agent, self.wa)))
        finally:
            db.close()

    def test_a_shared_source_can_only_be_managed_from_its_own_agent(self):
        self.upload(self.web, DOC_V1, "policies.txt", is_shared=True)
        res = self.client.patch(f"/api/agents/{self.wa}/knowledge/policies.txt", json={"is_shared": False}, headers=self.a_headers)
        self.assertEqual(404, res.status_code)
        self.assertTrue(self.chunks(self.web)[0].is_shared)

    def test_sharing_never_crosses_tenants(self):
        self.upload(self.web, DOC_V1, "policies.txt", is_shared=True)
        self.assertEqual([], self.sources(self.b_web, self.b_headers))
        db = SessionLocal()
        try:
            self.assertEqual([], knowledge_service.load_chunks(db, db.get(Agent, self.b_web)))
        finally:
            db.close()
        # and tenant B cannot touch A's knowledge through A's agent id
        self.assertEqual(404, self.client.patch(f"/api/agents/{self.web}/knowledge/policies.txt", json={"is_shared": False}, headers=self.b_headers).status_code)
        self.assertEqual(404, self.client.get(f"/api/agents/{self.web}/knowledge", headers=self.b_headers).status_code)


class ReindexAndStarterQuestionTests(KnowledgeApiBase):
    def test_reindex_rebuilds_chunks_from_the_stored_text(self):
        self.upload(self.web, DOC_V2)
        db = SessionLocal()
        try:
            db.query(KnowledgeChunk).filter(KnowledgeChunk.agent_id == self.web).update({"embedding": [0.0], "embedding_model": "stale", "chunk_index": 0})
            db.commit()
        finally:
            db.close()
        res = self.client.post(f"/api/agents/{self.web}/knowledge/reindex", headers=self.a_headers)
        self.assertEqual(200, res.status_code, res.text)
        self.assertEqual({"doc.txt"}, set(res.json()["sources"]))
        chunks = self.chunks(self.web)
        self.assertEqual(res.json()["sources"]["doc.txt"], len(chunks))
        self.assertTrue(all(len(c.embedding) == 64 and c.embedding_model != "stale" for c in chunks))
        self.assertEqual(list(range(len(chunks))), [c.chunk_index for c in chunks])

    def test_reindex_reconstructs_legacy_sources_that_have_no_stored_text(self):
        self.upload(self.web, DOC_V2)
        db = SessionLocal()
        try:
            db.query(KnowledgeSource).filter(KnowledgeSource.agent_id == self.web).delete()
            db.commit()
        finally:
            db.close()
        self.assertEqual(200, self.client.post(f"/api/agents/{self.web}/knowledge/reindex", headers=self.a_headers).status_code)
        db = SessionLocal()
        try:
            self.assertIsNotNone(db.scalar(select(KnowledgeSource).where(KnowledgeSource.agent_id == self.web)))
        finally:
            db.close()

    def test_reindex_is_tenant_scoped(self):
        self.assertEqual(404, self.client.post(f"/api/agents/{self.web}/knowledge/reindex", headers=self.b_headers).status_code)

    def test_reindex_preserves_the_shared_flag(self):
        self.upload(self.web, DOC_V1, is_shared=True)
        self.client.post(f"/api/agents/{self.web}/knowledge/reindex", headers=self.a_headers)
        self.assertTrue(all(c.is_shared for c in self.chunks(self.web)))

    def _widget_questions(self, agent_id):
        agent = self.client.get(f"/api/agents/{agent_id}", headers=self.a_headers).json()
        res = self.client.get(f"/api/widget/{agent_id}/config", headers=ORIGIN)
        return res.json()["quick_questions"], agent

    def test_starter_questions_are_generated_from_knowledge_and_served_to_the_widget(self):
        self.assertIsNone(self._widget_questions(self.web)[0])
        self.upload(self.web, DOC_V1)
        questions, _ = self._widget_questions(self.web)
        self.assertEqual(["Q1?", "Q2?", "Q3?"], [q["question"] for q in questions])
        self.assertEqual(1, self.starter.call_count)

    def test_they_are_regenerated_only_when_the_knowledge_changes(self):
        self.upload(self.web, DOC_V1)
        self.upload(self.web, DOC_V1)  # identical -> same fingerprint
        self.assertEqual(1, self.starter.call_count)
        self.upload(self.web, DOC_V2)  # changed
        self.assertEqual(2, self.starter.call_count)

    def test_owner_written_questions_win_and_are_never_overwritten(self):
        self.client.patch(f"/api/agents/{self.web}", json={"quick_questions": [{"question": "Mine?", "purpose": "x"}]}, headers=self.a_headers)
        self.upload(self.web, DOC_V1)
        self.starter.assert_not_called()
        questions, _ = self._widget_questions(self.web)
        self.assertEqual(["Mine?"], [q["question"] for q in questions])

    def test_removing_all_knowledge_clears_the_generated_questions(self):
        self.upload(self.web, DOC_V1)
        self.client.delete(f"/api/agents/{self.web}/knowledge/doc.txt", headers=self.a_headers)
        self.assertIsNone(self._widget_questions(self.web)[0])

    def test_a_generation_failure_never_breaks_the_upload(self):
        self.starter.side_effect = RuntimeError("openai down")
        self.assertEqual(201, self.upload(self.web, DOC_V1).status_code)


if __name__ == "__main__":
    unittest.main()
