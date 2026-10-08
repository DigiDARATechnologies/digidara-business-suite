import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from text_chunking import chunk_text

DOC = (Path(__file__).parent / "data" / "travel_agency_knowledge.txt").read_text(encoding="utf-8")


class HeadingAwareChunkingTests(unittest.TestCase):
    def setUp(self):
        self.chunks = chunk_text(DOC)

    def test_cancellation_policy_is_one_chunk_that_carries_its_heading(self):
        """The bug: the international refund tiers used to be a separate chunk with no mention of
        'cancellation'. Now domestic + international + notes live together under the heading."""
        chunk = next(c for c in self.chunks if "CANCELLATION AND REFUND POLICY" in c)
        self.assertTrue(chunk.startswith("7. CANCELLATION AND REFUND POLICY"))
        for needle in ("Domestic packages:", "90% refund", "International packages:", "85% refund", "Refunds are processed"):
            self.assertIn(needle, chunk)

    def test_no_orphan_international_chunk_without_the_heading(self):
        for chunk in self.chunks:
            if chunk.lstrip().startswith("International packages:"):
                self.fail("a chunk starts with a bare sub-block label, its heading was lost")

    def test_every_package_chunk_starts_with_its_own_heading(self):
        starts = [c.splitlines()[0] for c in self.chunks]
        self.assertTrue(any(s.startswith("3.2 KERALA BACKWATERS") for s in starts))
        kerala = next(c for c in self.chunks if c.startswith("3.2 KERALA"))
        self.assertIn("18,900", kerala)
        self.assertIn("houseboat", kerala)

    def test_section_heading_is_repeated_on_every_piece_of_a_long_section(self):
        faq = [c for c in self.chunks if c.startswith("9. FREQUENTLY ASKED QUESTIONS")]
        self.assertGreaterEqual(len(faq), 2)  # too long for one chunk
        self.assertEqual(sum(c.count("Q: ") for c in faq), DOC.count("\nQ: "))
        self.assertTrue(all(len(c.split()) <= 230 for c in faq))

    def test_a_tiny_heading_only_section_is_merged_with_the_next_one(self):
        goa = next(c for c in self.chunks if "3.1 GOA BEACH ESCAPE" in c)
        self.assertTrue(goa.startswith("3. DOMESTIC PACKAGES"))

    def test_numbered_list_items_are_not_headings(self):
        text = "Goals\n\n1. Understand what the traveler wants.\n2. Recommend suitable packages.\n\nMore text here that follows."
        chunks = chunk_text(text)
        self.assertEqual(1, len(chunks))

    def test_text_without_headings_still_chunks_by_paragraph(self):
        text = "\n\n".join(f"Paragraph {i} " + "word " * 40 for i in range(6))
        chunks = chunk_text(text, chunk_words=100)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c.split()) >= 30 for c in chunks))

    def test_window_fallback_for_one_giant_block_repeats_the_heading(self):
        text = "5. BIG SECTION\n" + " ".join(f"w{i}" for i in range(500))
        chunks = chunk_text(text, chunk_words=100, overlap_words=10)
        self.assertGreater(len(chunks), 3)
        self.assertTrue(all(c.startswith("5. BIG SECTION") for c in chunks))

    def test_empty_and_tiny_inputs(self):
        self.assertEqual([], chunk_text("   "))
        self.assertEqual(["hello"], chunk_text("hello"))


if __name__ == "__main__":
    unittest.main()
