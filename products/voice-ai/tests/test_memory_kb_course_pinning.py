import unittest

from app.livekit_agent.memory_kb import (
    DIGIDARA_TENANT_ID,
    _COURSE_LIST_QUESTION_RE,
    _OTHER_COURSE_INTENT_RE,
    search,
)


class EnglishCoursePinningTests(unittest.TestCase):
    """Real call 226 (2026-10-01): an English course-topics question got
    testimonials instead of the AI Systems Engineer curriculum."""

    def test_ai_engineer_topics_question_returns_the_curriculum(self):
        for question in (
            "what are the topics covered in AI Engineer course",
            "Like I'm asking what are the topics that will be covered as part of AI System Engineer course?",
        ):
            result = search(question, lang="en", tenant_id=DIGIDARA_TENANT_ID)
            first_fact = result.splitlines()[1]
            self.assertIn("AI Systems Engineer program", first_fact, question)

    def test_contact_question_returns_the_phone_number(self):
        result = search(
            "do you have a contact number or a website to reach the support team",
            lang="en", tenant_id=DIGIDARA_TENANT_ID,
        )
        self.assertIn("+91-95004-06945", result)

    def test_tamil_script_contact_question_on_english_call_finds_contact(self):
        # Call 227 saved "how can I contact them?" in Tamil script.
        result = search("ஓகே, ஹௌ கேன் ஐ கண்டாக்ட் அவர்கள்?", lang="en", tenant_id=DIGIDARA_TENANT_ID)
        self.assertIn("+91-95004-06945", result)

    def test_available_courses_question_leads_with_the_course_list(self):
        for question in (
            "What are the available courses in DigiDARA Technologies currently?",
            "Can you tell me more about the courses available in DigiDara Technologies?",
        ):
            result = search(question, lang="en", tenant_id=DIGIDARA_TENANT_ID)
            first_fact = result.split("\n- ")[1]
            self.assertIn("AI Systems Engineer", first_fact, question)

    def test_fee_question_is_not_treated_as_a_course_list_question(self):
        question = "what are the fees for your courses"
        self.assertTrue(_COURSE_LIST_QUESTION_RE.search(question))
        self.assertTrue(_OTHER_COURSE_INTENT_RE.search(question))

    def test_modules_question_is_answered_like_a_syllabus_question(self):
        # Call 228: "modules" got "not listed", "syllabus" worked a turn later.
        result = search(
            "What I actually want means, what are the modules covered in that AI and ML program?",
            lang="en", tenant_id=DIGIDARA_TENANT_ID,
        )
        self.assertIn("Supervised and Unsupervised Learning", result.split("\n- ")[1])

    def test_enroll_and_join_questions_find_the_enrollment_answer(self):
        for question in ("Okay, how can I enroll it?", "how do I join the course"):
            result = search(question, lang="en", tenant_id=DIGIDARA_TENANT_ID)
            self.assertIn("enroll", result.split("\n- ")[1].casefold(), question)


if __name__ == "__main__":
    unittest.main()
