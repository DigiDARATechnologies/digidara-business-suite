import unittest

from app.services.speech_text import to_speakable


class SpeakableTextTests(unittest.TestCase):
    """Call 228 (2026-10-01): the voice read "+91-95004-06945" as
    "1991-9500-406945" and spelled out a WhatsApp link."""

    def test_phone_number_is_spoken_in_digit_groups(self):
        self.assertEqual(
            to_speakable("Call +91-95004-06945 for help."),
            "Call plus nine one, nine five zero zero four, zero six nine four five for help.",
        )

    def test_plain_ten_digit_number_is_grouped(self):
        self.assertIn("nine five zero zero four, zero six nine four five", to_speakable("Call 9500406945"))

    def test_whatsapp_link_is_not_read_out(self):
        spoken = to_speakable("You can also WhatsApp via https://wa.me/919500406945.")
        self.assertEqual(spoken, "You can also WhatsApp on the same number.")

    def test_website_and_email_are_spoken_by_name(self):
        spoken = to_speakable(
            "Visit https://www.digidaratechnologies.com/courses or mail support@digidaratechnologies.com."
        )
        self.assertEqual(
            spoken,
            "Visit digidaratechnologies dot com slash courses or mail support at digidaratechnologies dot com.",
        )

    def test_long_form_links_are_replaced(self):
        spoken = to_speakable("Register: https://docs.google.com/forms/d/e/abc/viewform?usp=header. Thanks")
        self.assertEqual(spoken, "Register: the registration form we can share with you. Thanks")

    def test_ordinary_numbers_are_untouched(self):
        text = "The course is 3 months and the fee is 25000, starting 2026-10-15."
        self.assertEqual(to_speakable(text), text)


if __name__ == "__main__":
    unittest.main()
