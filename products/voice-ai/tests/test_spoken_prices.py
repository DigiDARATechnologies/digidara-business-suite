"""Prices must reach the AI voice as clear spoken words (25 Nov 2026: callers
could not understand prices said on calls)."""

import unittest
from unittest.mock import MagicMock, patch

from app.services.spoken_prices import number_words, spoken_prices


class NumberWordsTests(unittest.TestCase):
    def test_indian_number_system(self):
        cases = {
            0: "zero", 1: "one", 15: "fifteen", 45: "forty-five", 299: "two hundred ninety-nine",
            1500: "one thousand five hundred", 45000: "forty-five thousand",
            120000: "one lakh twenty thousand", 10_000_000: "one crore",
            15_050_000: "one crore fifty lakh fifty thousand",
        }
        for n, words in cases.items():
            self.assertEqual(number_words(n), words)


class SpokenPricesTests(unittest.TestCase):
    def test_price_formats_become_english_words(self):
        cases = {
            "Fee: ₹45,000/-": "Fee: forty-five thousand rupees",
            "₹ 45,000": "forty-five thousand rupees",
            "Rs. 1,20,000 only": "one lakh twenty thousand rupees only",
            "Rs.299 per person": "two hundred ninety-nine rupees per person",
            "INR 45000": "forty-five thousand rupees",
            "₹4.5 lakh": "four lakh fifty thousand rupees",
            "Rs 45k": "forty-five thousand rupees",
            "₹1.5 Cr": "one crore fifty lakh rupees",
            "45000/-": "forty-five thousand rupees",
            "45,000 rupees": "forty-five thousand rupees",
            "45000 ரூபாய் கட்டணம்": "forty-five thousand rupees கட்டணம்",
            "ரூ.5000 மட்டும்": "five thousand rupees மட்டும்",
            "₹40,000 - ₹50,000": "forty thousand to fifty thousand rupees",
            "₹40,000-50,000": "forty thousand to fifty thousand rupees",
            "₹2,999/month": "two thousand nine hundred ninety-nine rupees per month",
            "₹1": "one rupee",
            "₹99.50": "ninety-nine rupees and fifty paise",
        }
        for written, spoken in cases.items():
            self.assertEqual(spoken_prices(written), spoken, written)

    def test_numbers_that_are_not_money_are_untouched(self):
        for text in (
            "Call 9876543210 or +91 98765 43210",
            "Classes start 12/05/2026, the 2026 batch has 30 students",
            "Open 10-6, 5 Yrs experience, 3 months course, Hours 9:30",
            "",
        ):
            self.assertEqual(spoken_prices(text), text)
        self.assertEqual(spoken_prices(None), "")

    def test_no_symbol_or_digits_left_in_a_price_sentence(self):
        out = spoken_prices("Python course fee ₹45,000/- and Java Rs. 1,20,000 (EMI ₹5,000/month).")
        for leftover in ("₹", "Rs", "/-", "45", "1,20", "5,000"):
            self.assertNotIn(leftover, out)


class LiveCallPriceTests(unittest.TestCase):
    def test_call_instructions_and_greeting_carry_spoken_prices(self):
        from app.api import gemini_live as gl
        from app.api import openai_realtime as rt

        cursor = MagicMock()
        cursor.fetchone.side_effect = [{"name": "Acme"}, {}]
        db = MagicMock()
        db.cursor.return_value = cursor
        with patch.object(gl.campaign_service, "get_campaign_by_id", return_value={}), \
             patch.object(rt, "get_memory", return_value=[]), \
             patch.object(rt, "build_memory_context", return_value=""), \
             patch.object(rt, "get_full_knowledge", return_value="Python course fee ₹45,000/-"), \
             patch.object(rt, "_instructions", side_effect=lambda c, camp, lang, mem, kb, name: kb), \
             patch.object(rt, "_greeting_instruction", return_value="Offer: Rs. 1,20,000 only"):
            instructions, greeting = gl._build_instructions(
                db, {"id": 1, "tenant_id": 2}, 3, "corr")
        self.assertIn("Python course fee forty-five thousand rupees", instructions)
        self.assertNotIn("₹45,000", instructions)
        self.assertEqual(greeting, "Offer: one lakh twenty thousand rupees only")

    def test_speaking_rules_say_how_to_speak_prices(self):
        from app.api import gemini_live as gl
        rules = gl.GEMINI_SPEAKING_RULES
        self.assertIn("English number words", rules)
        self.assertIn("forty-five thousand rupees", rules)
        self.assertIn("Never say a currency symbol", rules)


if __name__ == "__main__":
    unittest.main()
