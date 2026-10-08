import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


import knowledge_service as ks
from ai_client import ChatUsage
from database import Base
from fakes import fake_embed
from models import Agent, KnowledgeChunk, Tenant


def _chunk(agent, source, index, text, *, shared=False, tenant_id=None):
    return KnowledgeChunk(
        agent_id=agent.id, tenant_id=tenant_id or agent.tenant_id, source_name=source, text=text,
        embedding=fake_embed([text])[0], embedding_model="fake", chunk_index=index, is_shared=shared,
    )


class KnowledgeSelectionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.tenant = Tenant(name="A")
        self.other_tenant = Tenant(name="B")
        self.db.add_all([self.tenant, self.other_tenant])
        self.db.flush()
        self.web = Agent(tenant_id=self.tenant.id, name="Web", channel="website", tone="x")
        self.wa = Agent(tenant_id=self.tenant.id, name="WA", channel="whatsapp", tone="x")
        self.other = Agent(tenant_id=self.other_tenant.id, name="Other", channel="website", tone="x")
        self.db.add_all([self.web, self.wa, self.other])
        self.db.flush()

    def tearDown(self):
        self.db.close()

    # ---- full context
    def test_small_knowledge_is_sent_whole_in_original_order_without_any_search(self):
        for i, text in reversed(list(enumerate(["alpha first", "beta second", "gamma third"]))):
            self.db.add(_chunk(self.web, "doc.txt", i, text))
        self.db.commit()
        with patch("knowledge_service.embed_texts") as embed, patch("knowledge_service.rewrite_query") as rewrite:
            ctx = ks.select_knowledge(self.db, self.web, "anything at all", [])
        self.assertEqual("full_context", ctx.mode)
        self.assertEqual(["alpha first", "beta second", "gamma third"], [c.text for c in ctx.chunks])
        embed.assert_not_called()
        rewrite.assert_not_called()
        self.assertEqual([], ctx.usages)

    def test_no_knowledge_means_no_context(self):
        ctx = ks.select_knowledge(self.db, self.web, "hello", [])
        self.assertEqual("none", ctx.mode)
        self.assertEqual([], ctx.chunks)

    # ---- retrieval
    def _big_kb(self):
        topics = ["cancellation refund policy international", "kerala houseboat munnar", "goa beach resort", "visa bali arrival",
                  "dubai desert safari", "maldives villa", "child pricing infant", "documents passport"]
        for i, topic in enumerate(topics):
            self.db.add(_chunk(self.web, "kb.txt", i, f"{topic} details and long explanation text " * 3))
        self.db.commit()

    def test_large_knowledge_rewrites_the_query_and_embeds_both(self):
        self._big_kb()
        history = [{"role": "user", "content": "visa for bali?"}, {"role": "assistant", "content": "long visa answer " * 50}]
        with patch.object(ks, "KB_FULL_CONTEXT_MAX_TOKENS", 10), \
                patch("knowledge_service.rewrite_query", return_value=("cancellation refund policy international trips", ChatUsage(20, 8))) as rewrite, \
                patch("knowledge_service.embed_texts", side_effect=fake_embed) as embed:
            ctx = ks.select_knowledge(self.db, self.web, "what about cancelling?", history)
        self.assertEqual("retrieval", ctx.mode)
        self.assertEqual("cancellation refund policy international trips", ctx.rewritten_query)
        self.assertEqual(["what about cancelling?", "cancellation refund policy international trips"], embed.call_args.args[0])
        rewrite.assert_called_once()
        self.assertEqual([ChatUsage(20, 8)], ctx.usages)  # rewrite tokens are reported for billing
        self.assertIn("cancellation", ctx.chunks[0].text)  # the old (Bali) topic did not win
        self.assertLessEqual(len(ctx.chunks), ks.TOP_K_CHUNKS)

    def test_rewrite_only_sees_the_last_four_messages(self):
        self._big_kb()
        history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"} for i in range(10)]
        with patch.object(ks, "KB_FULL_CONTEXT_MAX_TOKENS", 10), \
                patch("knowledge_service.rewrite_query", return_value=("q", ChatUsage(1, 1))) as rewrite, \
                patch("knowledge_service.embed_texts", side_effect=fake_embed):
            ks.select_knowledge(self.db, self.web, "next", history)
        self.assertEqual(["m6", "m7", "m8", "m9"], [m["content"] for m in rewrite.call_args.args[0]])

    def test_rewrite_failure_falls_back_to_the_raw_message(self):
        self._big_kb()
        with patch.object(ks, "KB_FULL_CONTEXT_MAX_TOKENS", 10), \
                patch("knowledge_service.rewrite_query", side_effect=RuntimeError("boom")), \
                patch("knowledge_service.embed_texts", side_effect=fake_embed) as embed:
            ctx = ks.select_knowledge(self.db, self.web, "goa beach resort", [])
        self.assertEqual(["goa beach resort"], embed.call_args.args[0])
        self.assertEqual("goa beach resort", ctx.rewritten_query)
        self.assertIn("goa", ctx.chunks[0].text)

    def test_embedding_failure_degrades_to_keyword_ranking_not_an_empty_answer(self):
        self._big_kb()
        with patch.object(ks, "KB_FULL_CONTEXT_MAX_TOKENS", 10), \
                patch("knowledge_service.rewrite_query", return_value=("kerala houseboat", ChatUsage(1, 1))), \
                patch("knowledge_service.embed_texts", side_effect=RuntimeError("down")):
            ctx = ks.select_knowledge(self.db, self.web, "kerala houseboat", [])
        self.assertTrue(ctx.chunks)
        self.assertIn("kerala", ctx.chunks[0].text)

    def test_weak_matches_are_still_returned_above_the_floor_but_nothing_below_it(self):
        self._big_kb()
        with patch.object(ks, "KB_FULL_CONTEXT_MAX_TOKENS", 10), patch.object(ks, "MIN_RELEVANCE_SCORE", 0.99), \
                patch.object(ks, "RELEVANCE_FLOOR", 0.15), \
                patch("knowledge_service.rewrite_query", return_value=("goa", ChatUsage(1, 1))), \
                patch("knowledge_service.embed_texts", side_effect=fake_embed):
            weak = ks.select_knowledge(self.db, self.web, "goa", [])
        self.assertTrue(weak.chunks, "never empty when something clears the low floor")
        with patch.object(ks, "KB_FULL_CONTEXT_MAX_TOKENS", 10), patch.object(ks, "RELEVANCE_FLOOR", 2.0), \
                patch.object(ks, "MIN_RELEVANCE_SCORE", 2.0), \
                patch("knowledge_service.rewrite_query", return_value=("zzz", ChatUsage(1, 1))), \
                patch("knowledge_service.embed_texts", side_effect=fake_embed):
            none = ks.select_knowledge(self.db, self.web, "zzz", [])
        self.assertEqual([], none.chunks)

    def test_keyword_boost_prefers_the_chunk_that_contains_the_exact_word(self):
        self.assertGreater(ks._keyword_boost({"houseboat"}, "one night houseboat stay"), ks._keyword_boost({"houseboat"}, "beach resort"))
        self.assertEqual(0.0, ks._keyword_boost(set(), "anything"))

    # ---- isolation + sharing
    def test_other_tenants_chunks_are_never_visible_even_if_shared(self):
        self.db.add(_chunk(self.web, "mine.txt", 0, "my own facts"))
        self.db.add(_chunk(self.other, "theirs.txt", 0, "secret competitor facts", shared=True))
        self.db.commit()
        texts = [c.text for c in ks.load_chunks(self.db, self.web)]
        self.assertEqual(["my own facts"], texts)

    def test_other_agents_chunks_are_visible_only_when_shared(self):
        self.db.add(_chunk(self.wa, "wa-private.txt", 0, "whatsapp only"))
        self.db.add(_chunk(self.wa, "wa-shared.txt", 0, "for every channel", shared=True))
        self.db.add(_chunk(self.web, "web.txt", 0, "website own"))
        self.db.commit()
        self.assertEqual(["website own", "for every channel"], [c.text for c in ks.load_chunks(self.db, self.web)])
        self.assertEqual(["whatsapp only", "for every channel"] if False else {"whatsapp only", "for every channel"}, {c.text for c in ks.load_chunks(self.db, self.wa)})

    def test_render_groups_by_source(self):
        a = _chunk(self.web, "a.txt", 0, "A1")
        b = _chunk(self.web, "a.txt", 1, "A2")
        c = _chunk(self.web, "b.txt", 0, "B1")
        out = ks.render_knowledge([a, b, c])
        self.assertEqual("[Source: a.txt]\n\nA1\n\nA2\n\n[Source: b.txt]\n\nB1", out)

    def test_knowledge_key_changes_when_text_changes(self):
        a = _chunk(self.web, "a.txt", 0, "one")
        b = _chunk(self.web, "a.txt", 0, "two")
        self.assertNotEqual(ks.knowledge_key([a]), ks.knowledge_key([b]))
        self.assertEqual(ks.knowledge_key([a]), ks.knowledge_key([a]))


if __name__ == "__main__":
    unittest.main()
