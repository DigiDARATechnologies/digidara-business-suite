"""BUG-018 (Voice AI Bugs, Low): knowledge-base writes accepted arbitrary collection names.

The shared KB created a new collection for any name (invisible to list/search/delete,
which only know the fixed set); the tenant KB accepted any string as the label.
"""

import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.api import rag
from app.api.tenant_knowledge import normalize_collection_label


class TenantCollectionLabelTests(unittest.TestCase):
    def test_normalises_case_and_spaces(self):
        self.assertEqual("refund_policy", normalize_collection_label("  Refund   Policy "))
        self.assertEqual("faq", normalize_collection_label("FAQ"))
        self.assertEqual("a-b_c1", normalize_collection_label("a-b_c1"))

    def test_junk_is_a_422(self):
        for bad in ("", "   ", None, "x" * 41, "-lead", "a/b", "a;drop", "naïve", "a\x00b", "../etc"):
            with self.subTest(bad=bad):
                with self.assertRaises(HTTPException) as raised:
                    normalize_collection_label(bad)
                self.assertEqual(422, raised.exception.status_code)

    def test_forty_characters_is_the_limit(self):
        self.assertEqual("a" * 40, normalize_collection_label("a" * 40))


class SharedKbCollectionTests(unittest.TestCase):
    def test_unknown_collection_is_refused_before_anything_is_written(self):
        doc = rag.DocumentIn(collection="does_not_exist", doc_id="d1", text="hello")
        with patch.object(rag, "_require_rag"), patch.object(rag.rag_service, "add_document") as add:
            with self.assertRaises(HTTPException) as raised:
                rag.add_document(doc)
        self.assertEqual(422, raised.exception.status_code)
        add.assert_not_called()

    def test_a_known_collection_still_works(self):
        doc = rag.DocumentIn(collection=rag.ALL_KNOWN_COLLECTIONS[0], doc_id="d1", text="hello")
        with patch.object(rag, "_require_rag"), patch.object(rag.rag_service, "add_document", return_value=2) as add:
            result = rag.add_document(doc)
        add.assert_called_once()
        self.assertEqual(2, result.chunks_inserted)


if __name__ == "__main__":
    unittest.main()
