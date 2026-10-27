import unittest
from app.services.conversation_policy_service import build_greeting_instruction
from app.api.openai_realtime import _greeting_instruction

class WorkspaceGreetingTests(unittest.TestCase):
    def test_unknown_topic_is_neutral_for_every_language_and_live_path(self):
        for language in ("english","tamil"):
            for builder in (lambda: build_greeting_instruction(language,{},tenant_name="Gia Holidays"),lambda: _greeting_instruction({},language,"Gia Holidays")):
                instruction=builder()
                self.assertIn("Gia Holidays",instruction)
                self.assertIn("AI voice assistant",instruction)
                self.assertNotIn("course",instruction.lower())
                self.assertNotIn("Machine Learning",instruction)
                self.assertNotIn("your enquiry",instruction)

    def test_travel_subject_does_not_acquire_course_suffix(self):
        for language in ("english","tamil"):
            instruction=build_greeting_instruction(language,{"investigated_course":"Bali holiday"},tenant_name="Gia Holidays")
            self.assertIn("Bali holiday",instruction)
            self.assertNotIn("course",instruction.lower())

    def test_explicit_education_subject_keeps_its_type(self):
        for language in ("english","tamil"):
            instruction=build_greeting_instruction(language,{"investigated_course":"Digital Marketing","internship_or_course":"Internship"})
            self.assertIn("Digital Marketing internship",instruction)
