"""19 Nov 2026: the caller's wait before the reply's voice starts.

1. The first piece of a reply goes to the voice at a comma after ~40
   characters (was 65), or at a word boundary after ~80 characters with no
   punctuation (was: wait for the full stop).
2. The "thinking" filler no longer skips real questions because of
   substring matches ("book" contains "ok ") or because a Tamil question is
   only two words long.
"""

import os
import unittest
from unittest.mock import patch

from app.services import thinking_filler as tf
from app.services.speech_chunks import extract_speech_chunks


class EarlyFirstChunkTests(unittest.TestCase):
    def test_comma_after_forty_characters_starts_the_voice(self):
        text = "We can arrange a free demo class for you this week, and the timing is flexible"
        chunks, left = extract_speech_chunks(text, first_chunk=True)
        self.assertEqual(chunks, ["We can arrange a free demo class for you this week."])
        self.assertEqual(left, "and the timing is flexible")

    def test_tamil_clause_starts_the_voice(self):
        text = "நம்ம கோர்ஸ்ல நீங்க ப்ராக்டிகலா நிறைய விஷயம் கத்துக்கலாம், அப்புறம்"
        chunks, left = extract_speech_chunks(text, first_chunk=True)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(left, "அப்புறம்")

    def test_long_unpunctuated_text_starts_on_a_word_boundary(self):
        text = (
            "நம்ம கோர்ஸ்ல நீங்க ப்ராக்டிகலா நிறைய விஷயம் கத்துக்கலாம் "
            "அதுக்கு அப்புறம் ப்ராஜெக்ட் பண்ணலாம் இன்டர்ன்ஷிப்"
        )
        chunks, left = extract_speech_chunks(text, first_chunk=True)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(left, "இன்டர்ன்ஷிப்")  # possibly still streaming: held back
        self.assertEqual(f"{chunks[0]} {left}", text)

    def test_short_or_numeric_text_still_waits(self):
        for text in (
            "Okay, please tell me more",
            "Sure, I can help",
            "Our support number is 91 98459 79090 and you can call us any time of the day",
            "The course fee is 30000 rupees for the full program and it includes the internship",
        ):
            chunks, left = extract_speech_chunks(text, first_chunk=True)
            self.assertEqual((chunks, left), ([], text), text)

    def test_only_the_first_piece_is_early(self):
        text = "We can arrange a free demo class for you this week, and the timing is flexible"
        self.assertEqual(extract_speech_chunks(text, first_chunk=False), ([], text))

    def test_thresholds_are_tunable_and_bounded(self):
        text = "We can arrange a free demo class for you this week, and the timing is flexible"
        with patch.dict(os.environ, {"TTS_FIRST_CHUNK_MIN_CHARS": "65"}):
            self.assertEqual(extract_speech_chunks(text, first_chunk=True)[0], [])
        with patch.dict(os.environ, {"TTS_FIRST_CHUNK_MIN_CHARS": "1"}):  # clamped to 20
            chunks, _ = extract_speech_chunks("Sure thing, we can do that", first_chunk=True)
            self.assertEqual(chunks, [])


class FillerGateTests(unittest.TestCase):
    def test_substrings_of_closing_words_do_not_block(self):
        for text in ("I want to book a demo class", "can I book the slot tomorrow"):
            self.assertTrue(tf.wants_filler(text, ending=False, intent="question"), text)

    def test_two_word_tamil_question_gets_a_filler(self):
        self.assertTrue(tf.wants_filler("ஃபீஸ் எவ்வளவு", ending=False, intent="question"))

    def test_okay_inside_a_longer_question_is_not_a_goodbye(self):
        self.assertTrue(tf.wants_filler(
            "okay so what is the fee for the data science course", ending=False, intent="question",
        ))

    def test_closing_turns_still_get_no_filler(self):
        for text in (
            "Sir, okay, thank you", "சரி ஓகே நன்றி சார்", "ok bye see you",
            "தேவை இல்லை இப்போ", "சரி ஓகே", "that is all I wanted to know thank you",
        ):
            self.assertFalse(tf.wants_filler(text, ending=False, intent="question"), text)

    def test_one_word_turns_get_no_filler(self):
        self.assertFalse(tf.wants_filler("எவ்வளவு", ending=False, intent="question"))
        self.assertTrue(tf.wants_filler("fees?", ending=False, intent="question"))


if __name__ == "__main__":
    unittest.main()
