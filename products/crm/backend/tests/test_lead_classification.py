import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"

from flask import Flask

from services.ai_service import classify_lead, note_intent_signal


def lead(notes, **overrides):
    values = {
        "name": "Test Lead",
        "lead_category": "internship",
        "course_name": None,
        "internship_name": "Web Development Internship",
        "business_requirement": None,
        "service": "Web Development Internship",
        "source": "whatsapp",
        "status": "new",
        "deal_value": None,
        "phone": "9000000000",
        "email": None,
        "notes": notes,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class LeadClassificationTestCase(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config["GROQ_API_KEY"] = None
        self.context = self.app.app_context()
        self.context.push()

    def tearDown(self):
        self.context.pop()

    def test_immediate_internship_and_fee_note_is_hot_without_llm(self):
        result = classify_lead(lead("He needs the internship immediately and is asking for the fee structure."))
        self.assertEqual(result["tag"], "hot")
        self.assertGreaterEqual(result["score"], 82)

    def test_fee_only_enquiry_is_warm(self):
        result = classify_lead(lead("He is asking for the internship fee structure."))
        self.assertEqual(result["tag"], "warm")

    def test_negative_intent_takes_priority_over_urgency_words(self):
        self.assertEqual(note_intent_signal("Not interested. Do not contact me today."), "cold")
        result = classify_lead(lead("Not interested. Do not contact me today."))
        self.assertEqual(result["tag"], "cold")

    @patch("groq.Groq")
    def test_llm_warm_response_cannot_downgrade_explicit_immediate_intent(self, groq):
        self.app.config["GROQ_API_KEY"] = "test-key"
        response = MagicMock()
        response.choices[0].message.content = (
            '{"tag":"warm","score":62,"reason":"Interested",'
            '"factors":"Asked fees","next_best_action":"Send details"}'
        )
        groq.return_value.chat.completions.create.return_value = response

        result = classify_lead(lead("Wants to join immediately and needs the payment details."))

        self.assertEqual(result["tag"], "hot")
        self.assertGreaterEqual(result["score"], 82)


if __name__ == "__main__":
    unittest.main()
