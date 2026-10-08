import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

import ai_engine
from fakes import completion, fake_llm
from lead_validation import is_valid_email, is_valid_text, normalize_number, normalize_phone, validate_field_value
from models import Lead
from test_ai_engine import EngineBase


class FieldTypeRules(unittest.TestCase):
    def test_email_needs_a_real_domain_and_ending(self):
        for good in ("sanjay@gmail.com", "a.b+c@mail.co.in", "x@sub.example.org"):
            self.assertTrue(is_valid_email(good), good)
        for bad in ("sanjay@gmail", "sanjay@gmail.", "sanjay@.com", "@gmail.com", "sanjay.gmail.com", "san jay@gmail.com", "a@b..com", "987@23.com"):
            self.assertFalse(is_valid_email(bad), bad)

    def test_text_is_letters_only_in_any_language(self):
        for good in ("Priya Sharma", "O'Neil-Smith", "Dr. A. P. J. Kalam", "José", "அருண்", "प्रिया शर्मा", "Studio & Co"):
            self.assertTrue(is_valid_text(good), good)
        for bad in ("Arjun 2", "12345", "98765 43210", "name@x.com", "😀", "", "   ", "a" * 201):
            self.assertFalse(is_valid_text(bad), bad)

    def test_number_is_digits_only(self):
        self.assertEqual(normalize_number("150000"), "150000")
        self.assertEqual(normalize_number("1,50,000"), "150000")
        self.assertEqual(normalize_number("12.5"), "12.5")
        for bad in ("12a", "abc", "1e5", "-5", "", "12.", "₹500", "5 lakh"):
            self.assertIsNone(normalize_number(bad), bad)

    def test_indian_phone_accepts_only_indian_mobiles_and_stores_e164(self):
        for good in ("98765 43210", "9876543210", "+91 98765 43210", "+91-98765-43210", "09876543210", "919876543210", "(+91) 98765.43210"):
            self.assertEqual(normalize_phone(good, "IN"), "+919876543210", good)
        for bad in ("5876543210", "98765 4321", "987654321012", "+44 7911 123456", "+1 650 253 0000", "9876543210abc",
                    "call me", "9999999999", "+", "", "98765+43210"):
            self.assertIsNone(normalize_phone(bad, "IN"), bad)

    def test_other_countries_and_any(self):
        self.assertEqual(normalize_phone("+44 7911 123456", "GB"), "+447911123456")
        self.assertIsNone(normalize_phone("+91 98765 43210", "GB"))
        self.assertEqual(normalize_phone("+1 650-253-0000", "US"), "+16502530000")
        self.assertIsNone(normalize_phone("+1 650-253-0000", "CA"))  # +1 is shared; must be a Canadian number
        self.assertEqual(normalize_phone("+44 7911 123456", "ANY"), "+447911123456")
        self.assertEqual(normalize_phone("+91 98765 43210", "ANY"), "+919876543210")
        self.assertIsNone(normalize_phone("9876543210", "ANY"))  # no country code, can't tell which country

    def test_error_messages_name_the_field(self):
        self.assertIn("valid email", validate_field_value("email", "x@y", "Work email")[1])
        self.assertIn("Work email", validate_field_value("email", "x@y", "Work email")[1])
        self.assertIn("valid phone", validate_field_value("phone", "abc", "Mobile")[1])
        self.assertIn("text only", validate_field_value("text", "Arjun 2", "Name")[1])
        self.assertIn("digits only", validate_field_value("number", "abc", "Budget")[1])
        self.assertIn("question", validate_field_value("text", "what are your hours?", "Address")[1])


class SaveLeadValidation(EngineBase):
    def setUp(self):
        super().setUp()
        self.agent.lead_capture_fields = [
            {"key": "name", "label": "Name", "type": "text", "mode": "required"},
            {"key": "budget", "label": "Budget", "type": "number", "mode": "optional"},
            {"key": "company", "label": "Company", "type": "text", "mode": "optional"},
        ]
        self.db.commit()

    def save(self, args):
        conv = self.conversation()
        with fake_llm(completion("", tool_calls=[("save_lead", args)]), completion("ok")):
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "details", "website")
        lead = self.db.scalar(select(Lead).where(Lead.conversation_id == conv.id))
        return reply.tool_calls[0]["result"], lead

    def test_invalid_values_are_rejected_and_never_stored(self):
        result, lead = self.save({
            "name": "Arjun 2", "email": "sanjay@gmail", "phone": "+44 7911 123456", "intent_score": "Warm",
            "fields": {"Budget": "about 5 lakh", "Company": "Acme 99"},
        })
        self.assertEqual(set(result["rejected"]), {"name", "email", "phone", "Budget", "Company"})
        self.assertEqual((lead.name, lead.email, lead.phone), (None, None, None))
        self.assertFalse(lead.custom_fields)

    def test_valid_values_are_stored_by_type(self):
        result, lead = self.save({
            "name": "Arjun Rao", "email": "arjun@gmail.com", "phone": "98765 43210", "intent_score": "Hot",
            "fields": {"Budget": "1,50,000", "Company": "Acme Travels"},
        })
        self.assertEqual(result["rejected"], {})
        self.assertEqual((lead.name, lead.email, lead.phone), ("Arjun Rao", "arjun@gmail.com", "+919876543210"))
        self.assertEqual(lead.custom_fields, {"budget": "150000", "company": "Acme Travels"})

    def test_an_agent_set_to_any_country_accepts_a_foreign_number_with_country_code(self):
        self.agent.phone_region = "ANY"
        self.db.commit()
        _, lead = self.save({"phone": "+44 7911 123456", "intent_score": "Warm"})
        self.assertEqual(lead.phone, "+447911123456")


if __name__ == "__main__":
    unittest.main()
