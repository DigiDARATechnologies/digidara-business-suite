"""Campaign-scoped knowledge: a tenant can give its inbound receptionist
(through the receptionist's linked campaign) and each outbound campaign
different documents. NULL scope = shared by every call, as before."""

import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api.tenant_knowledge import resolve_campaign_scope
from app.livekit_agent import memory_kb as kb
from app.services import tenant_knowledge_service

TENANT = 9101  # not DigiDARA: no seed content mixed in


def _doc(doc_id, text, campaign_id=None, collection="faq"):
    return kb.Document(f"{doc_id}__0", text, collection, {"campaign_id": campaign_id})


OFFER_Q = "is there any discount offer on the annual plan?"
REFUND_Q = "how long do refund requests take?"

CORPUS = [
    _doc("shared_hours", "Office hours are 9 to 6, Monday to Saturday."),
    _doc("inbound_refunds", "Refund requests are handled within 7 days.", campaign_id=1),
    _doc("outbound_offer", "Diwali offer: 20 percent discount on the annual plan.", campaign_id=2),
]


class _ScopedKbTest(unittest.TestCase):
    def setUp(self):
        kb.invalidate_tenant_index(TENANT)
        self._patch = patch.object(kb, "_build_corpus", return_value=CORPUS)
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        kb.invalidate_tenant_index(TENANT)


class SearchScopeTests(_ScopedKbTest):
    def test_outbound_campaign_sees_its_own_and_shared_docs_only(self):
        offer = kb.search(OFFER_Q, "en", tenant_id=TENANT, campaign_id=2)
        self.assertIn("Diwali offer", offer)
        refund = kb.search(REFUND_Q, "en", tenant_id=TENANT, campaign_id=2)
        self.assertNotIn("Refund requests are handled", refund)

    def test_inbound_campaign_does_not_see_outbound_offer(self):
        result = kb.search(OFFER_Q, "en", tenant_id=TENANT, campaign_id=1)
        self.assertNotIn("Diwali offer", result)
        self.assertIn("Refund requests", kb.search(REFUND_Q, "en", tenant_id=TENANT, campaign_id=1))

    def test_shared_docs_reach_every_campaign(self):
        for campaign_id in (1, 2, 77):
            self.assertIn("Office hours", kb.search("office hours", "en", tenant_id=TENANT, campaign_id=campaign_id))

    def test_no_campaign_means_no_filter(self):
        # Dashboard chat / Playground pass no campaign and still see everything.
        self.assertIn("Diwali offer", kb.search(OFFER_Q, "en", tenant_id=TENANT))


class OverviewScopeTests(_ScopedKbTest):
    def test_core_facts_leave_out_other_campaigns_docs(self):
        inbound = kb.get_core_facts("en", tenant_id=TENANT, campaign_id=1)
        self.assertIn("Refund requests", inbound)
        self.assertNotIn("Diwali offer", inbound)
        outbound = kb.get_core_facts("en", tenant_id=TENANT, campaign_id=2)
        self.assertIn("Diwali offer", outbound)
        self.assertNotIn("Refund requests", outbound)

    def test_fast_context_leaves_out_other_campaigns_docs(self):
        context = kb.get_fast_context("en", tenant_id=TENANT, campaign_id=1)
        self.assertIn("Office hours", context)
        self.assertNotIn("Diwali offer", context)


class StorageTests(unittest.TestCase):
    def test_add_document_stores_the_campaign_scope_on_every_chunk(self):
        db = MagicMock()
        with patch.object(tenant_knowledge_service, "invalidate_tenant_index"), \
             patch.object(tenant_knowledge_service, "chunk_text", return_value=["a", "b"]):
            tenant_knowledge_service.add_document(
                db, TENANT, lang="en", collection="faq", doc_id="d", text="a b", campaign_id=5,
            )
        inserts = [c.args for c in db.cursor.return_value.execute.call_args_list if "INSERT" in c.args[0]]
        self.assertEqual(len(inserts), 2)
        self.assertTrue(all(args[1][-1] == 5 for args in inserts))

    def test_loader_carries_campaign_scope_into_metadata(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = [{
            "collection": "faq", "doc_id": "d", "chunk_index": 0, "chunk_text": "x",
            "metadata_json": None, "campaign_id": 3,
        }]
        docs = kb._load_tenant_chunks(db, TENANT, "en")
        self.assertEqual(docs[0].metadata["campaign_id"], 3)


class ResolveCampaignScopeTests(unittest.TestCase):
    def test_blank_means_shared(self):
        self.assertIsNone(resolve_campaign_scope(MagicMock(), TENANT, ""))
        self.assertIsNone(resolve_campaign_scope(MagicMock(), TENANT, None))

    def test_own_campaign_is_accepted(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {"id": 4}
        self.assertEqual(resolve_campaign_scope(db, TENANT, "4"), 4)
        sql, params = db.cursor.return_value.execute.call_args.args
        self.assertIn("tenant_id=%s", sql)
        self.assertEqual(params, (4, TENANT))

    def test_other_tenants_campaign_or_junk_is_rejected(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        with self.assertRaises(HTTPException):
            resolve_campaign_scope(db, TENANT, "4")
        with self.assertRaises(HTTPException):
            resolve_campaign_scope(MagicMock(), TENANT, "abc")


class TamilCallsSeeEnglishOnlyUploadsTests(unittest.TestCase):
    """2026-10-04 test calls 232/233: an English-only offer document was
    invisible to every Tamil caller."""

    def setUp(self):
        kb.invalidate_tenant_index(TENANT)

    def tearDown(self):
        kb.invalidate_tenant_index(TENANT)

    def _db(self, en_rows, ta_rows):
        db = MagicMock()

        def execute(sql, params):
            db._rows = ta_rows if params[1] == "ta" else en_rows
        db.cursor.return_value.execute.side_effect = execute
        db.cursor.return_value.fetchall.side_effect = lambda: db._rows
        return db

    @staticmethod
    def _row(doc_id, text, campaign_id=None):
        return {"collection": "offers", "doc_id": doc_id, "chunk_index": 0,
                "chunk_text": text, "metadata_json": None, "campaign_id": campaign_id}

    def test_english_only_upload_is_in_the_tamil_corpus(self):
        db = self._db([self._row("offer", "Special offer: free counselling session.")], [])
        with patch.object(kb, "_tenant_synonyms", return_value=[]):
            ids = [d.id for d in kb._build_corpus("ta", TENANT, db)]
        self.assertIn("offer__0", ids)

    def test_tamil_version_wins_over_the_english_one(self):
        db = self._db(
            [self._row("offer", "Special offer in English.")],
            [self._row("offer", "தமிழில் சிறப்பு ஆஃபர்.")],
        )
        corpus = kb._build_corpus("ta", TENANT, db)
        self.assertEqual([d.text for d in corpus], ["தமிழில் சிறப்பு ஆஃபர்."])


    def test_tamil_only_upload_is_in_the_english_corpus(self):
        # 2026-10-05: tenant 21 has 110 Tamil documents and no English ones,
        # so its English calls had no business knowledge at all.
        db = self._db([], [self._row("fees", "கட்டணம் counsellor confirm பண்ணுவாங்க.")])
        ids = [d.id for d in kb._build_corpus("en", TENANT, db)]
        self.assertIn("fees__0", ids)

    def test_english_version_wins_over_the_tamil_one_on_english_calls(self):
        db = self._db(
            [self._row("fees", "Fees are confirmed by a counsellor.")],
            [self._row("fees", "கட்டணம் counsellor confirm பண்ணுவாங்க.")],
        )
        corpus = kb._build_corpus("en", TENANT, db)
        self.assertEqual([d.text for d in corpus], ["Fees are confirmed by a counsellor."])

class DominantMatchLeadsTests(_ScopedKbTest):
    def test_far_better_match_comes_before_the_overview_for_a_general_question(self):
        question = "is there any special offer this week?"
        self.assertTrue(kb.is_generic_inquiry(question))
        result = kb.search(question, "en", tenant_id=TENANT, campaign_id=2)
        self.assertIn("Diwali offer", result.split("\n- ")[1])


class CampaignScopedMatchLeadsTests(unittest.TestCase):
    """2026-10-04: a Tamil "any offer?" matched the inbound-only offer (3.2)
    below DigiDARA's generic company doc (6.3) and the answer was buried."""

    def setUp(self):
        kb.invalidate_tenant_index(TENANT)
        corpus = [
            _doc("company", "We offer services products plans and details for every business plan offer.", collection="company"),
            _doc("special", "Special offer: free counselling session this week.", campaign_id=2, collection="offers"),
            _doc("noise", "Our office address is the main road.", campaign_id=2, collection="contact"),
        ]
        self._patch = patch.object(kb, "_build_corpus", return_value=corpus)
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        kb.invalidate_tenant_index(TENANT)

    def test_matching_campaign_doc_leads_even_when_a_shared_doc_scores_higher(self):
        result = kb.search("any special offer plans this week?", "en", tenant_id=TENANT, campaign_id=2)
        self.assertIn("free counselling", result.split("\n- ")[1])

    def test_without_the_campaign_the_shared_doc_keeps_its_rank(self):
        result = kb.search("any special offer plans this week?", "en", tenant_id=TENANT, campaign_id=1)
        self.assertNotIn("free counselling", result)


if __name__ == "__main__":
    unittest.main()
