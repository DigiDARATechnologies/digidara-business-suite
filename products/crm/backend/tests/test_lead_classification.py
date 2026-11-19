import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"

from flask import Flask

from services.ai_service import classify_lead, note_intent_signal
from services.lead_scoring_service import classify_and_apply_lead_type, lead_scoring_signature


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

    def test_stage_does_not_make_uninterested_or_unqualified_notes_hot(self):
        for notes, expected in (
            ("", "cold"),
            ("Staff called, but the lead has no current requirement.", "cold"),
            ("Asked only for the course fees.", "warm"),
        ):
            with self.subTest(notes=notes):
                result = classify_lead(lead(notes, status="qualified"))
                self.assertEqual(result["tag"], expected)
                self.assertLess(result["score"], 75)

    def test_status_only_edit_does_not_change_scoring_signature(self):
        before = lead("Not interested", status="new")
        after = lead("Not interested", status="qualified")
        self.assertEqual(lead_scoring_signature(before), lead_scoring_signature(after))

    @patch("services.lead_scoring_service.scoring_available", return_value=True)
    @patch("services.lead_scoring_service.classify_lead_type")
    def test_structured_course_and_internship_types_do_not_require_llm_guessing(self, classifier, _available):
        for category, expected in (("course", "Course Enquiry"), ("internship", "Internship Enquiry")):
            with self.subTest(category=category):
                row = SimpleNamespace(lead_category=category, tenant_id=7, notes="", lead_type=None)
                result = classify_and_apply_lead_type(row)
                self.assertEqual(result["lead_type"], expected)
                self.assertEqual(result["status"], "classified")
                self.assertEqual(row.lead_type, expected)
        classifier.assert_not_called()

    def test_staff_suggestion_does_not_override_lead_reply(self):
        notes = "Staff: You can join immediately. Lead: I only want the fee details."
        self.assertEqual(note_intent_signal(notes), "warm")

    def test_latest_explicit_lead_intent_wins(self):
        notes = "Lead: Not interested last week. Lead: I want to join immediately now."
        self.assertEqual(note_intent_signal(notes), "hot")

    def test_negative_intent_takes_priority_over_urgency_words(self):
        self.assertEqual(note_intent_signal("Not interested. Do not contact me today."), "cold")
        result = classify_lead(lead("Not interested. Do not contact me today."))
        self.assertEqual(result["tag"], "cold")

    def test_informal_negative_wording_is_not_mistaken_for_immediate_intent(self):
        notes = "He just enquiry\nhe is not interest to join immediately\nmaybe he join later."

        self.assertEqual(note_intent_signal(notes), "cold")
        result = classify_lead(lead(notes))

        self.assertEqual(result["tag"], "cold")
        self.assertLessEqual(result["score"], 30)

    def test_tentative_later_interest_is_warm_not_hot(self):
        result = classify_lead(lead("Maybe she will join later after discussing with her family."))

        self.assertEqual(result["tag"], "warm")
        self.assertLess(result["score"], 75)

    def test_affirmative_immediate_joining_remains_hot(self):
        result = classify_lead(lead("She wants to join immediately."))

        self.assertEqual(result["tag"], "hot")
        self.assertGreaterEqual(result["score"], 82)

    @patch("groq.Groq")
    def test_llm_cannot_promote_negated_immediate_intent(self, groq):
        self.app.config["GROQ_API_KEY"] = "test-key"
        response = MagicMock()
        response.choices[0].message.content = (
            '{"tag":"hot","score":95,"reason":"Immediate keyword",'
            '"factors":"join immediately","next_best_action":"Call now"}'
        )
        groq.return_value.chat.completions.create.return_value = response

        result = classify_lead(lead("He is not interest to join immediately; maybe he will join later."))

        self.assertEqual(result["tag"], "cold")
        self.assertLessEqual(result["score"], 30)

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

    @patch("groq.Groq")
    def test_llm_hot_response_cannot_promote_fee_only_notes(self, groq):
        self.app.config["GROQ_API_KEY"] = "test-key"
        response = MagicMock()
        response.choices[0].message.content = (
            '{"tag":"hot","score":92,"reason":"Qualified stage",'
            '"factors":"Stage","next_best_action":"Call now"}'
        )
        groq.return_value.chat.completions.create.return_value = response

        result = classify_lead(lead("Asked only for the course fees.", status="qualified"))

        self.assertEqual(result["tag"], "warm")
        self.assertLess(result["score"], 75)


if __name__ == "__main__":
    unittest.main()
