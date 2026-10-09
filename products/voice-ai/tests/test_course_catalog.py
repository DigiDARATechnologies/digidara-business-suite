"""Call 332 (9 Oct 2026): named courses and "which courses?" must reach their own syllabus docs."""

import inspect
import unittest
from unittest.mock import MagicMock

from app.api import openai_realtime
from app.services import course_catalog as cc
from app.services.conversation_policy_service import build_turn_knowledge_context


class KeyTests(unittest.TestCase):
    def test_course_names_in_english_tamil_and_tanglish(self):
        self.assertEqual(cc.course_keys("I would want to know the topics for data science."), ["data_science_analytics"])
        self.assertEqual(cc.course_keys("ப்ராம்ட் இன்ஜினியரிங் syllabus"), ["prompt_engineering"])
        self.assertEqual(cc.course_keys("full stack python course"), ["python_full_stack"])
        self.assertEqual(cc.course_keys("மிஷின் லெர்னிங் பற்றி சொல்லுங்க"), ["ai_machine_learning"])
        self.assertEqual(cc.course_keys("what is the fee"), [])

    def test_catalog_questions(self):
        for text in ("what courses are available", "Which courses do you offer?", "என்ன course இருக்கு?"):
            self.assertTrue(cc.is_catalog_question(text), text)
        self.assertFalse(cc.is_catalog_question("data science syllabus"))


class FactsTests(unittest.TestCase):
    def test_loads_the_named_course_and_the_catalog(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = [{"chunk_text": "X course - overview"}]
        text = cc.course_facts(db, 42, "what courses are available, and data science topics?")
        patterns = [c.args[1][1] for c in db.cursor.return_value.execute.call_args_list]
        self.assertEqual(patterns[0], "syllabus\_\_catalog\_\_%")
        self.assertIn("syllabus\_\_data_science_analytics\_\_%", patterns)
        self.assertIn("- X course - overview", text)

    def test_follow_up_uses_the_course_just_discussed(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = []
        cc.course_facts(db, 42, "what are the modules?", "Prompt Engineering is a 9-week course.")
        patterns = [c.args[1][1] for c in db.cursor.return_value.execute.call_args_list]
        self.assertEqual(patterns, ["syllabus\_\_prompt_engineering\_\_%"])

    def test_wired_and_reference_counts_as_confirmed(self):
        self.assertIn("course_catalog.course_facts(", inspect.getsource(openai_realtime))
        self.assertIn("official, confirmed", build_turn_knowledge_context("- fact", "english"))


if __name__ == "__main__":
    unittest.main()
