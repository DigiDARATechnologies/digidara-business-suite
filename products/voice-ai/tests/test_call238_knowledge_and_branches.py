"""Real call 238 (2026-10-05): a caller asked for the office address three
times before getting it. ASR wrote "ஆஃபீஸ் அடுத்தது", the transcript-keyword
lookup returned ISO certificates, every call was anchored to a "course
enquiry", and the model said it had no address although the address was in
its overview. Fixes: the whole knowledge base in the session when it fits,
always-on branches, no course anchor for callers without an enquiry, and
per-turn facts framed as additions to what the model already knows."""

import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.livekit_agent import memory_kb as kb
from app.services.conversation_policy_service import (
    build_response_instruction,
    build_turn_knowledge_context,
)
from app.services.tenant_branch_service import build_branches_context, create_branch

TENANT = 9303


def _doc(doc_id, text, collection="faq", campaign_id=None):
    meta = {"campaign_id": campaign_id} if campaign_id is not None else {}
    return kb.Document(f"{doc_id}__0", text, collection, meta)


class FullKnowledgeTests(unittest.TestCase):
    def setUp(self):
        kb.invalidate_tenant_index(TENANT)

    def tearDown(self):
        kb.invalidate_tenant_index(TENANT)

    def _full(self, corpus, **kwargs):
        with patch.object(kb, "_build_corpus", return_value=corpus):
            return kb.get_full_knowledge("en", tenant_id=TENANT, **kwargs)

    def test_small_knowledge_base_is_given_in_full(self):
        full = self._full([
            _doc("contact", "Office: 12 Mount Road, Chennai 600002.", "contact"),
            _doc("fees", "Fees are confirmed by a counsellor.", "pricing"),
        ])
        self.assertIn("Mount Road", full)
        self.assertIn("counsellor", full)
        self.assertIn("never say you don't have information", full)

    def test_too_large_knowledge_base_falls_back_to_retrieval(self):
        big = [_doc(f"d{i}", f"fact {i} " + "word " * 400) for i in range(60)]
        self.assertIsNone(self._full(big))

    def test_can_be_switched_off(self):
        with patch.dict(os.environ, {"FULL_KNOWLEDGE_MAX_TOKENS": "0"}):
            self.assertIsNone(self._full([_doc("a", "Some fact.")]))

    def test_other_campaigns_documents_are_left_out(self):
        full = self._full([
            _doc("shared", "Shared fact for every call."),
            _doc("mine", "Inbound-only offer.", campaign_id=2),
            _doc("theirs", "Outbound-only offer.", campaign_id=1),
        ], campaign_id=2)
        self.assertIn("Inbound-only", full)
        self.assertNotIn("Outbound-only", full)

    def test_default_budget_covers_a_15k_token_knowledge_base(self):
        # Tenant 21 (~14.6k tokens of Tamil) fell back to keyword retrieval at 9k.
        self.assertGreaterEqual(kb._full_knowledge_budget(), 15000)

    def test_digidara_tamil_knowledge_base_fits_and_has_the_address(self):
        full = kb.get_full_knowledge("ta", tenant_id=kb.DIGIDARA_TENANT_ID)
        self.assertIsNotNone(full)
        self.assertIn("620002", full)


class RealtimeWiringTests(unittest.TestCase):
    def test_full_knowledge_replaces_per_turn_retrieval_and_branches_are_always_added(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("full_knowledge = get_full_knowledge(", source)
        self.assertIn(
            "if not use_full_knowledge and not is_recall_turn(transcript, transcript_lines) and should_retrieve_knowledge(transcript, response_language):",
            source,
        )
        self.assertIn("build_branches_context(list_branches(db, tenant_id))", source)


class BranchesContextTests(unittest.TestCase):
    TRICHY = {"name": "Head office", "city": "Trichy", "address": "Periyasamy Tower, Trichy 620002",
              "phone": "+91 95004 06945", "hours": "Mon-Sat 9:30-7:30"}
    CHENNAI = {"name": "Chennai branch", "city": "Chennai", "address": "12 Mount Road, Chennai 600002",
               "phone": None, "hours": None}

    def test_no_branches_adds_nothing(self):
        self.assertEqual(build_branches_context([]), "")

    def test_single_branch_is_given_directly(self):
        text = build_branches_context([self.TRICHY])
        self.assertIn("Periyasamy Tower, Trichy 620002", text)
        self.assertIn("only location", text)
        self.assertIn("Never say you don't have the address", text)

    def test_several_branches_ask_for_the_city(self):
        text = build_branches_context([self.TRICHY, self.CHENNAI])
        self.assertIn("12 Mount Road", text)
        self.assertIn("ask which city", text)
        self.assertIn("Chennai, Trichy", text)
        self.assertIn("Never mix details from two branches", text)

    def test_create_is_scoped_to_the_tenant(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 7
        db.cursor.return_value.fetchall.return_value = [{"id": 7, **self.TRICHY, "map_url": None, "sort_order": 0}]
        create_branch(db, TENANT, {**self.TRICHY})
        sql, params = db.cursor.return_value.execute.call_args_list[0].args
        self.assertIn("INSERT INTO tenant_branches", sql)
        self.assertEqual(params[0], TENANT)


class InstructionCleanupTests(unittest.TestCase):
    def test_inbound_caller_without_enquiry_is_not_anchored_to_a_course(self):
        instruction = build_response_instruction(
            "tamil", "எனக்கு ஆஃபீஸ் அடுத்தது வேண்டும்.", customer={"id": 44, "name": "Inbound caller"},
        )
        self.assertNotIn("enquiry-தான் topic", instruction)

    def test_lead_with_enquiry_is_still_anchored(self):
        instruction = build_response_instruction(
            "tamil", "fees எவ்வளவு?", customer={"id": 42, "investigated_course": "Digital Marketing"},
        )
        self.assertIn("Original enquiry is untrusted reference only", instruction)
        self.assertIn("latest stated requirement", instruction)
        self.assertNotIn("different DigiDARA", instruction)

    def test_turn_facts_add_to_known_knowledge(self):
        context = build_turn_knowledge_context("- Some fact about ISO.", "tamil")
        self.assertIn("never say you don't have it", context)


if __name__ == "__main__":
    unittest.main()
