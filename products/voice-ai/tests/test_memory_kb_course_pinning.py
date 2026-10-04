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

    def test_list_question_beats_a_named_or_recent_course(self):
        # Call 228: "digital marketing" (in the question, or in the assistant's
        # last line) pinned that one course, so the list left out AI Systems
        # Engineer and then the bot could "only confirm" Digital Marketing.
        from app.api.openai_realtime import knowledge_query_for_turn

        last_line = "If you need help with fees, syllabus, or start dates for Digital Marketing, just ask."
        for question in (
            "Apart from digital marketing, what are the other courses available in digital technologies?",
            "Can you list again the courses offered in Digital Technologies?",
        ):
            result = search(
                knowledge_query_for_turn(question, {}, last_line),
                lang="en", tenant_id=DIGIDARA_TENANT_ID,
            )
            self.assertIn("AI Systems Engineer", result.split("\n- ")[1], question)

    def test_single_course_questions_still_get_that_course(self):
        from app.api.openai_realtime import knowledge_query_for_turn

        last_line = "If you need help with fees, syllabus, or start dates for Digital Marketing, just ask."
        for question, expected in (
            ("Can you explain the data science and analytics course?", "Data Science"),
            ("Okay, what about the AI and ML course?", "Machine Learning"),
        ):
            result = search(
                knowledge_query_for_turn(question, {}, last_line),
                lang="en", tenant_id=DIGIDARA_TENANT_ID,
            )
            self.assertIn(expected, result.split("\n- ")[1], question)


class TamilCourseListTests(unittest.TestCase):
    """Real call 229 (2026-10-04): both Tamil course-list questions got only
    AI/ML -- the assistant's own previous line (fees/enrollment menu, then
    "AI and Machine Learning") steered the Tamil retrieval instead."""

    LIST_MARKER = "AI Systems Engineer"

    def _first_fact(self, caller, assistant):
        query = f"{caller} (Assistant had just said: {assistant})"
        result = search(query, lang="ta", tenant_id=DIGIDARA_TENANT_ID)
        return result.split("\n- ")[1]

    def test_list_question_after_a_fees_menu_returns_the_course_list(self):
        fact = self._first_fact(
            "டிஜிடாரா டெக்னாலஜிசஸ் என்னென்ன கோர்ஸ் பண்ணாங்க?",
            "Course தொடர்பானதை சொல்லுங்க—fees, duration, syllabus, அல்லது enrollment மாதிரி என்ன வேண்டுமானாலும்.",
        )
        self.assertIn(self.LIST_MARKER, fact)
        self.assertIn("Data Science", fact)

    def test_other_courses_after_assistant_named_one_returns_the_full_list(self):
        fact = self._first_fact(
            "ஓகே வேற எந்த கோர்ஸ் இல்லையா?",
            "எனக்குத் தெரிந்தது AI and Machine Learning course இருக்கிறது, 3 மாதம்",
        )
        self.assertIn(self.LIST_MARKER, fact)
        self.assertIn("Python Full Stack", fact)

    def test_caller_named_course_still_wins_for_a_specific_question(self):
        fact = self._first_fact(
            "digital marketing course எத்தனை மாதம்?", "Data Science course இருக்கு.",
        )
        self.assertIn("Digital Marketing", fact)

    def test_caller_fees_question_is_not_turned_into_a_course_list(self):
        fact = self._first_fact("fees எவ்வளவு?", "AI and Machine Learning course மூணு மாதம்.")
        self.assertIn("fees", fact.lower())


if __name__ == "__main__":
    unittest.main()
