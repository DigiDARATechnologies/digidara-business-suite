"""Multi-tenant behaviour of the live-call knowledge lookup.

Calls 202/203 (2026-09-21) showed the Tamil path answering "I only have
limited info" although the knowledge base was loaded: it starts with no
business knowledge and depends on per-turn keyword search, which missed
"என்ன offer பண்ணறாங்க?". These tests pin the general fix -- a per-tenant
overview built from the tenant's OWN knowledge base, a generic-question
fallback, tenant-editable synonyms -- against several fake tenants that have
nothing to do with DigiDARA, so the behaviour cannot be tuned to it.
"""

import json
import os
import unittest
from unittest import mock

from app.livekit_agent import memory_kb
from app.livekit_agent.memory_kb import (
    _expand_query,
    get_core_facts,
    invalidate_tenant_index,
    is_generic_inquiry,
    search,
)
from app.services.conversation_policy_service import build_initial_session_instructions

CLINIC, SHOP, SCHOOL, EMPTY = 2, 3, 4, 5


class FakeCursor:
    def __init__(self, db):
        self._db = db
        self._rows = []

    def execute(self, sql, params=()):
        text = " ".join(sql.split()).lower()
        tenant_id = params[0]
        if "from knowledge_chunks" in text:
            lang = params[1]
            rows = [
                row for row in self._db.chunks
                if row["tenant_id"] == tenant_id and row["lang"] == lang
            ]
            self._rows = sorted(rows, key=lambda r: (r["doc_id"], r["chunk_index"]))
        elif "from tenant_synonyms" in text:
            self._rows = [r for r in self._db.synonyms if r["tenant_id"] == tenant_id]
        else:  # pragma: no cover - a query this fake does not know is a test bug
            raise AssertionError(f"unexpected SQL: {sql}")

    def fetchall(self):
        return list(self._rows)


class FakeDB:
    def __init__(self):
        self.chunks = []
        self.synonyms = []

    def cursor(self):
        return FakeCursor(self)

    def add(self, tenant_id, collection, doc_id, text, lang="ta", metadata=None):
        self.chunks.append({
            "tenant_id": tenant_id, "lang": lang, "collection": collection,
            "doc_id": doc_id, "chunk_index": 0, "chunk_text": text,
            "metadata_json": json.dumps(metadata) if metadata else None,
        })


def build_db() -> FakeDB:
    db = FakeDB()
    # A dental clinic: nothing to do with courses.
    db.add(CLINIC, "about", "clinic_about",
           "Sunrise Dental Clinic Madurai-ல் இருக்கு. 12 வருடமா family dental care செய்றோம்.")
    db.add(CLINIC, "services", "clinic_services",
           "Teeth cleaning, root canal treatment, braces மற்றும் teeth whitening சேவைகள் உண்டு.")
    db.add(CLINIC, "hours", "clinic_hours",
           "Clinic திங்கள் முதல் சனி காலை 9 மணி முதல் இரவு 8 மணி வரை திறந்திருக்கும்.")
    db.add(CLINIC, "contact", "clinic_contact",
           "Appointment-க்கு +91 90000 11111 call அல்லது WhatsApp பண்ணலாம்.")
    # A furniture shop.
    db.add(SHOP, "products", "shop_products",
           "Teak wood sofa sets, dining tables, wardrobes மற்றும் office chairs விற்பனை செய்றோம்.")
    db.add(SHOP, "delivery", "shop_delivery",
           "Coimbatore-க்குள் free home delivery; மற்ற ஊர்களுக்கு transport charge உண்டு.")
    # A school.
    db.add(SCHOOL, "admissions", "school_admissions",
           "Green Valley School-ல் LKG முதல் 10th வரை admission உண்டு.")
    db.add(SCHOOL, "fees", "school_fees",
           "Annual fees details office-ல் கிடைக்கும்.")
    return db


def reset_caches():
    memory_kb._CORPUS_CACHE.clear()
    memory_kb._INDEX_CACHE.clear()
    memory_kb._CORE_FACTS_CACHE.clear()
    memory_kb._SYNONYM_CACHE.clear()


class TenantOverviewTests(unittest.TestCase):
    def setUp(self):
        reset_caches()
        self.db = build_db()

    def tearDown(self):
        reset_caches()

    def test_general_question_gets_the_tenants_own_overview(self):
        """The exact question that failed for DigiDARA, for a clinic."""
        result = search("என்ன offer பண்ணறாங்க?", lang="ta", tenant_id=CLINIC, db=self.db).lower()
        self.assertIn("root canal", result)
        self.assertIn("appointment", result)

    def test_english_general_question_works_too(self):
        result = search("What do you offer?", lang="en", tenant_id=SHOP, db=self.db).lower()
        # English tenants get no Tamil-only content, but the shop has none in
        # English here, so this proves the fallback is silent, not a crash.
        self.assertIsInstance(result, str)

    def test_every_tenant_gets_only_its_own_facts(self):
        for tenant, needle in ((CLINIC, "root canal"), (SHOP, "sofa"), (SCHOOL, "admission")):
            facts = get_core_facts("ta", tenant_id=tenant, db=self.db).lower()
            self.assertIn(needle, facts)
        clinic = get_core_facts("ta", tenant_id=CLINIC, db=self.db).lower()
        shop = get_core_facts("ta", tenant_id=SHOP, db=self.db).lower()
        self.assertNotIn("sofa", clinic)
        self.assertNotIn("root canal", shop)

    def test_no_digidara_content_or_branding_reaches_another_tenant(self):
        forbidden = ("digidara", "trichy", "lead flux", "senthil", "langchain", "internship")
        for tenant in (CLINIC, SHOP, SCHOOL):
            outputs = [
                get_core_facts("ta", tenant_id=tenant, db=self.db),
                search("என்ன offer பண்ணறாங்க?", lang="ta", tenant_id=tenant, db=self.db),
                search("product founder services details", lang="ta", tenant_id=tenant, db=self.db),
            ]
            for text in outputs:
                for word in forbidden:
                    self.assertNotIn(word, text.lower(), f"tenant {tenant} leaked {word!r}")

    def test_other_tenants_do_not_get_digidara_query_expansions(self):
        self.assertIn("Lead Flux", _expand_query("product பத்தி", "ta", tenant_id=1))
        self.assertNotIn("Lead Flux", _expand_query("product பத்தி", "ta", tenant_id=CLINIC))
        self.assertNotIn("Senthil", _expand_query("founder", "ta", tenant_id=SHOP))

    def test_search_header_never_brands_another_tenant_as_digidara(self):
        other = search("root canal treatment evlo aagum", lang="ta", tenant_id=CLINIC, db=self.db)
        self.assertTrue(other.startswith("Tamil Knowledge Base:"), other[:60])
        digidara = search("fees என்ன", lang="ta", tenant_id=1, db=None)
        self.assertTrue(digidara.startswith("DigiDara Tamil Knowledge Base:"))

    def test_overview_represents_every_topic_before_repeating_one(self):
        with mock.patch.dict(os.environ, {"TAMIL_CORE_FACTS_MAX_CHARS": "700"}):
            reset_caches()
            facts = get_core_facts("ta", tenant_id=CLINIC, db=self.db)
        for collection in ("about", "services", "hours", "contact"):
            self.assertIn(f"[{collection}]", facts)

    def test_overview_respects_the_character_budget(self):
        with mock.patch.dict(os.environ, {"TAMIL_CORE_FACTS_MAX_CHARS": "400"}):
            reset_caches()
            facts = get_core_facts("ta", tenant_id=CLINIC, db=self.db)
        self.assertLessEqual(len(facts), 430)

    def test_documents_the_tenant_pins_come_first(self):
        db = build_db()
        db.add(SHOP, "policy", "shop_warranty",
               "எல்லா furniture-க்கும் 5 வருட warranty.", metadata={"core": True})
        reset_caches()
        with mock.patch.dict(os.environ, {"TAMIL_CORE_FACTS_MAX_CHARS": "300"}):
            facts = get_core_facts("ta", tenant_id=SHOP, db=db)
        self.assertIn("warranty", facts)

    def test_a_question_that_matches_nothing_still_gets_the_overview(self):
        result = search("zzqx wvvpt kkjhg lmnop", lang="ta", tenant_id=CLINIC, db=self.db).lower()
        self.assertIn("root canal", result)

    def test_a_tenant_with_no_knowledge_gets_nothing_not_digidaras(self):
        self.assertEqual(get_core_facts("ta", tenant_id=EMPTY, db=self.db), "")
        self.assertEqual(search("என்ன offer பண்ணறாங்க?", lang="ta", tenant_id=EMPTY, db=self.db), "")

    def test_an_empty_overview_is_not_cached_forever(self):
        self.assertEqual(get_core_facts("ta", tenant_id=EMPTY, db=self.db), "")
        self.db.add(EMPTY, "about", "new_doc", "Blue Bird Bakery-ல் fresh cakes கிடைக்கும்.")
        invalidate_tenant_index(EMPTY)
        self.assertIn("cakes", get_core_facts("ta", tenant_id=EMPTY, db=self.db).lower())


class TenantSynonymTests(unittest.TestCase):
    def setUp(self):
        reset_caches()
        self.db = build_db()

    def tearDown(self):
        reset_caches()

    def test_a_synonym_makes_a_new_wording_find_the_right_document(self):
        query = "எனக்கு வாய் சுத்தம் பண்ணணும் எப்போ வரலாம்"
        # Nothing in the clinic's documents shares a word with this query, so
        # the lookup falls back to the overview and the cleaning document is
        # not the first thing the model is shown.
        before = search(query, lang="ta", tenant_id=CLINIC, db=self.db).splitlines()
        self.assertNotIn("teeth cleaning", before[1].lower())
        self.db.synonyms.append({
            "tenant_id": CLINIC, "lang": "ta", "term": "வாய் சுத்தம்",
            "expansion": "teeth cleaning",
        })
        invalidate_tenant_index(CLINIC)
        after = search(query, lang="ta", tenant_id=CLINIC, db=self.db).splitlines()
        self.assertIn("teeth cleaning", after[1].lower())

    def test_one_tenants_synonym_never_applies_to_another(self):
        self.db.synonyms.append({
            "tenant_id": CLINIC, "lang": "any", "term": "ஆஃபர்",
            "expansion": "whitening",
        })
        self.assertIn("whitening", _expand_query("ஆஃபர் என்ன", "ta", tenant_id=CLINIC, db=self.db))
        self.assertNotIn("whitening", _expand_query("ஆஃபர் என்ன", "ta", tenant_id=SHOP, db=self.db))

    def test_a_synonym_for_one_language_does_not_apply_to_the_other(self):
        self.db.synonyms.append({
            "tenant_id": SHOP, "lang": "en", "term": "couch", "expansion": "sofa",
        })
        self.assertIn("sofa", _expand_query("couch price", "en", tenant_id=SHOP, db=self.db))
        self.assertNotIn("sofa", _expand_query("couch price", "ta", tenant_id=SHOP, db=self.db))

    def test_a_database_without_the_synonyms_table_still_works(self):
        class NoTableDB(FakeDB):
            def cursor(self):
                cursor = FakeCursor(self)
                original = cursor.execute

                def execute(sql, params=()):
                    if "tenant_synonyms" in sql:
                        raise RuntimeError("Table 'tenant_synonyms' doesn't exist")
                    return original(sql, params)

                cursor.execute = execute
                return cursor

        db = NoTableDB()
        db.chunks = build_db().chunks
        self.assertIn("root canal", search("என்ன offer பண்ணறாங்க?", lang="ta", tenant_id=CLINIC, db=db).lower())


class GenericInquiryTests(unittest.TestCase):
    def test_general_questions_are_recognised(self):
        for text in (
            "என்ன offer பண்ணறாங்க?", "What do you offer?", "any offers?",
            "என்ன limited information உங்களிடம் இருக்கு?", "tell me about your business",
            "உங்க சேவைகள் பத்தி சொல்லுங்க", "ஆஃபர் ஏதாவது இருக்கா",
        ):
            self.assertTrue(is_generic_inquiry(text), text)

    def test_specific_questions_are_not_treated_as_general(self):
        for text in (
            "கட்டணம் எவ்வளவு?", "syllabus என்ன", "உங்க முகவரி என்ன?", "what time do you open",
        ):
            self.assertFalse(is_generic_inquiry(text), text)

    def test_what_the_assistant_just_said_does_not_make_a_question_general(self):
        folded = "கட்டணம் எவ்வளவு? (Assistant had just said: what do you offer? any offers?)"
        self.assertFalse(is_generic_inquiry(folded))


class DigidaraRegressionTests(unittest.TestCase):
    """The two DigiDARA questions from call #202, through DigiDARA's own path."""

    def setUp(self):
        reset_caches()

    def test_what_do_you_offer_returns_the_course_list(self):
        result = search("என்ன offer பண்ணறாங்க?", lang="ta", tenant_id=1, db=None)
        self.assertIn("Data Science and Analytics", result)

    def test_digital_marketing_written_in_tamil_script_finds_digital_marketing(self):
        result = search(
            "உங்களிடம் எந்த இன்ஃபர்மேஷனுமே டிஜிட்டலாப்பற்றி இல்லையா?",
            lang="ta", tenant_id=1, db=None,
        ).lower()
        self.assertIn("digital marketing", result)


class PromptTests(unittest.TestCase):
    def test_the_overview_is_added_to_the_tamil_prompt_only_when_given(self):
        customer = {"name": "Test"}
        without = build_initial_session_instructions("tamil", customer, {}, None, "Acme")
        same = build_initial_session_instructions("tamil", customer, {}, None, "Acme", "")
        self.assertEqual(without, same)
        overview = "Business overview (approved facts).\n- [services] Root canal."
        with_facts = build_initial_session_instructions(
            "tamil", customer, {}, None, "Acme", overview,
        )
        self.assertIn("Root canal", with_facts)
        self.assertTrue(with_facts.startswith(without))


if __name__ == "__main__":
    unittest.main()
