"""Real call 235 (2026-10-04): three issues on one outbound call."""

import unittest

from app.api.openai_realtime import _greeting_instruction
from app.services.conversation_policy_service import build_greeting_instruction, classify_intent
from app.services.speech_text import speakable_links

INTERNSHIP_LEAD = {
    "id": 42, "name": "Ranjeeth",
    "investigated_course": "Digital Marketing", "internship_or_course": "Internship",
}


class PoliteLanguageSwitchTests(unittest.TestCase):
    """"தமிழ்ல பேசலாமா?" was missed, so ASR, voice and the farewell stayed
    English while the model answered in Tamil."""

    def test_inflected_and_polite_requests_switch(self):
        for text, current in (
            ("தமிழ்ல பேசலாமா?", "english"),
            ("tamil la pesalama", "english"),
            ("Can we continue in English?", "tamil"),
            ("இங்கிலீஷ்ல பேசலாமா?", "tamil"),
        ):
            self.assertEqual(classify_intent(text, current), "language_switch", text)

    def test_naming_a_language_without_a_request_is_not_a_switch(self):
        self.assertNotEqual(classify_intent("Tamil course fees enna?", "english"), "language_switch")


class SpeakableLinksTests(unittest.TestCase):
    """English calls use OpenAI's own voice; a raw wa.me link in the
    knowledge text was read out character by character."""

    def test_links_and_emails_become_speakable_digits_stay(self):
        text = (
            "Enroll via https://www.digidaratechnologies.com/, call +91-95004-06945, "
            "or WhatsApp https://wa.me/919500406945; email support@digidaratechnologies.com."
        )
        spoken = speakable_links(text)
        self.assertNotIn("https://", spoken)
        self.assertNotIn("wa.me", spoken)
        self.assertNotIn("@", spoken)
        self.assertIn("digidaratechnologies dot com", spoken)
        self.assertIn("WhatsApp on the same number", spoken)
        self.assertIn("+91-95004-06945", spoken)

    def test_whatsapp_word_before_a_bare_link_is_not_doubled(self):
        self.assertEqual(
            speakable_links("or WhatsApp https://wa.me/919500406945 today"),
            "or WhatsApp on the same number today",
        )

    def test_empty_text_is_unchanged(self):
        self.assertEqual(speakable_links(""), "")


class GreetingNamesTheLeadTypeTests(unittest.TestCase):
    """An Internship lead was greeted about a "Digital Marketing course"."""

    def test_tamil_greeting_uses_internship(self):
        text = build_greeting_instruction("tamil", INTERNSHIP_LEAD)
        self.assertIn("Digital Marketing internship", text)
        self.assertNotIn("(course, enquiry)", text)

    def test_english_greeting_uses_internship(self):
        text = _greeting_instruction(INTERNSHIP_LEAD, "english")
        self.assertIn("Digital Marketing internship", text)

    def test_course_lead_still_says_course(self):
        lead = {**INTERNSHIP_LEAD, "internship_or_course": "Course"}
        self.assertIn("Digital Marketing course", build_greeting_instruction("tamil", lead))


if __name__ == "__main__":
    unittest.main()
