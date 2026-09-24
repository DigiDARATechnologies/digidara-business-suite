"""BUG-021 (Voice AI Bugs, Medium): the KB chunker ignored its size limit for punctuation-free text.

chunk_text(max_chars=600) split only on sentence punctuation, so a long paragraph
without '.', '!' or '?' (or a pasted table, a URL list, unspaced text) came back as
ONE chunk of any size, and the carried-over overlap could push even a normal chunk
past the limit. Every chunk must now be <= max_chars and no text may be lost.
"""

import random
import re
import unittest

from app.services.rag_service import chunk_text


def _words(text):
    return re.findall(r"\S+", text)


class ChunkSizeLimitTests(unittest.TestCase):
    def test_punctuation_free_text_is_split_at_word_boundaries(self):
        text = " ".join(f"word{n}" for n in range(1500))  # ~10 KB, no sentence punctuation
        chunks = chunk_text(text, max_chars=600)
        self.assertGreater(len(chunks), 10)
        self.assertTrue(all(len(chunk) <= 600 for chunk in chunks), max(len(c) for c in chunks))
        self.assertTrue(all(chunk.strip() for chunk in chunks))
        self.assertEqual(set(_words(text)), set(_words(" ".join(chunks))), "every word is still present")

    def test_a_single_unbroken_token_is_hard_cut_without_losing_a_character(self):
        text = "x" * 5000
        chunks = chunk_text(text, max_chars=600)
        self.assertTrue(all(len(chunk) <= 600 for chunk in chunks))
        self.assertEqual(text, "".join(chunks))

    def test_unspaced_script_and_url_lists_are_bounded_too(self):
        tamil = "தமிழ்" * 400  # no spaces, no punctuation
        urls = ",".join(f"https://example.com/path/{n}" for n in range(200))
        for text in (tamil, urls):
            with self.subTest(sample=text[:12]):
                chunks = chunk_text(text, max_chars=600)
                self.assertTrue(all(len(c) <= 600 for c in chunks))
                self.assertEqual(text, "".join(chunks))

    def test_the_overlap_can_never_push_a_chunk_over_the_limit(self):
        # sentences that nearly fill a chunk on their own: 590 chars + overlap 80 used to give 670
        sentences = [("s" * 589) + "." for _ in range(6)]
        chunks = chunk_text(" ".join(sentences), max_chars=600, overlap=80)
        self.assertTrue(all(len(chunk) <= 600 for chunk in chunks), [len(c) for c in chunks])

    def test_an_overlap_larger_than_the_limit_is_clamped(self):
        chunks = chunk_text(" ".join(["alpha beta gamma."] * 200), max_chars=50, overlap=500)
        self.assertTrue(all(len(chunk) <= 50 for chunk in chunks))

    def test_size_limit_and_word_coverage_hold_for_many_random_documents(self):
        rng = random.Random(21)
        alphabet = "abcdefghij  .!?"
        for trial in range(200):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 4000)))
            max_chars = rng.choice([40, 100, 600])
            with self.subTest(trial=trial, max_chars=max_chars):
                chunks = chunk_text(text, max_chars=max_chars, overlap=rng.choice([0, 20, 80]))
                if text.strip():
                    self.assertTrue(all(len(c) <= max_chars for c in chunks), max(len(c) for c in chunks))
                # words shorter than the limit are never split, so each must still appear
                covered = set(_words(" ".join(chunks)))
                for word in set(_words(text)):
                    if len(word) < max_chars // 2:
                        self.assertIn(word, covered)

    def test_normal_text_behaves_as_before(self):
        short = "A short FAQ answer."
        self.assertEqual([short], chunk_text(short))
        self.assertEqual([""], chunk_text("   "))
        paragraph = " ".join(f"This is sentence number {n} about fees and timings." for n in range(60))
        chunks = chunk_text(paragraph, max_chars=600, overlap=80)
        self.assertTrue(all(len(c) <= 600 for c in chunks))
        self.assertGreater(len(chunks), 3)
        self.assertTrue(chunks[0].startswith("This is sentence number 0"))
        self.assertTrue(chunks[-1].endswith("sentence number 59 about fees and timings."))

    def test_consecutive_chunks_still_overlap_for_context(self):
        paragraph = " ".join(f"Sentence {n} talks about batch timings and fees." for n in range(80))
        chunks = chunk_text(paragraph, max_chars=300, overlap=60)
        overlaps = sum(1 for a, b in zip(chunks, chunks[1:]) if a[-20:] in b)
        self.assertGreater(overlaps, len(chunks) // 2, "overlap is preserved where it fits")


if __name__ == "__main__":
    unittest.main()
