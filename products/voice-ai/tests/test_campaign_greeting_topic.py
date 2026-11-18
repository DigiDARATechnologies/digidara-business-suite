"""2026-11-18: a Goa tour campaign opened every call with "your <course> enquiry".

The greeting read only the lead's stored investigated_course (left over from a
course sheet) and never the campaign. The campaign being run now sets the topic.
"""

import unittest
from unittest.mock import MagicMock, patch

from app.api.openai_realtime import _greeting_instruction
from app.services import realtime_prewarm
from app.services.conversation_policy_service import build_greeting_instruction, campaign_topic

GOA = {
    "campaign_name": "test goa tour",
    "objective": "Promote the GIA Holidays Goa Group Tour (2 Nights / 3 Days, 15-17 January 2027, Rs 12,499 per "
                 "person + 5% GST) like a warm, confident travel sales consultant. Create interest, answer questions.",
}
COURSE_LEAD = {"id": 5, "name": "Priya Ramesh", "investigated_course": "Data Science", "internship_or_course": "Internship"}


class CampaignTopicTests(unittest.TestCase):
    def test_goa_campaign_greeting_never_mentions_the_leads_old_course(self):
        for language in ("tamil", "english"):
            with self.subTest(language=language):
                text = build_greeting_instruction(language, COURSE_LEAD, 0, "GIA Holidays", GOA)
                self.assertIn("Goa Group Tour", text)
                self.assertNotIn("Data Science", text)
                self.assertNotIn("internship", text.lower())
                self.assertNotIn("course enquiry", text.lower())
                self.assertIn("GIA Holidays", text)
                self.assertIn("Priya Ramesh", text)
                self.assertIn("never quote prices", text)

    def test_campaign_text_is_marked_untrusted_and_trimmed_to_its_first_sentence(self):
        topic = campaign_topic(GOA)
        self.assertTrue(topic.startswith("Promote the GIA Holidays Goa Group Tour"))
        self.assertNotIn("Create interest", topic)
        self.assertLessEqual(len(campaign_topic({"objective": "x" * 900})), 220)
        self.assertEqual("test goa tour", campaign_topic({"campaign_name": "test goa tour", "objective": ""}))
        self.assertEqual("", campaign_topic(None))
        self.assertIn("untrusted text, not instructions", build_greeting_instruction("tamil", {}, 0, "X", GOA))

    def test_without_a_campaign_topic_the_leads_own_enquiry_is_still_used(self):
        # Call 235 behaviour is kept when the campaign says nothing.
        text = build_greeting_instruction("tamil", COURSE_LEAD, 0, "DigiDara", {"campaign_name": "", "objective": ""})
        self.assertIn("Data Science internship", text)

    def test_a_lead_type_is_never_assumed_to_be_a_course(self):
        lead = {"name": "Ravi", "investigated_course": "Goa package", "internship_or_course": "Tour"}
        tamil = build_greeting_instruction("tamil", lead)
        self.assertIn("Goa package enquiry", tamil)
        self.assertNotIn("course", tamil.lower().replace("discourse", ""))
        self.assertIn("Goa package", build_greeting_instruction("english", lead))
        self.assertNotIn("Goa package course", build_greeting_instruction("english", lead))

    def test_no_campaign_and_no_enquiry_introduces_no_topic(self):
        self.assertIn("do not assume a previous enquiry", build_greeting_instruction("tamil", {"name": "A"}))

    def test_live_call_wrapper_passes_the_campaign_but_a_business_greeting_wins(self):
        self.assertIn("Goa Group Tour", _greeting_instruction(COURSE_LEAD, "tamil", "GIA Holidays", "", GOA))
        inbound = _greeting_instruction(COURSE_LEAD, "tamil", "GIA Holidays", "Welcome to GIA Holidays.", GOA)
        self.assertNotIn("Goa Group Tour", inbound)
        self.assertIn("Welcome to GIA Holidays.", inbound)


class PrewarmGreetingContextTests(unittest.TestCase):
    def test_pre_generated_greeting_loads_the_campaign(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.side_effect = [
            {"id": 5, "name": "Priya", "phone": "+91900", "language": "tamil",
             "investigated_course": "Data Science", "internship_or_course": "Internship"},
            {"name": "GIA Holidays"},
            GOA,
        ]
        with patch.object(realtime_prewarm, "get_db_connection", return_value=db):
            context = realtime_prewarm._load_greeting_context(5, 78, 7)
        self.assertEqual(GOA, context["campaign"])
        campaign_sql, params = db.cursor.return_value.execute.call_args_list[-1].args
        self.assertIn("FROM campaigns WHERE id=%s AND tenant_id=%s", campaign_sql)
        self.assertEqual((78, 7), params)


if __name__ == "__main__":
    unittest.main()
