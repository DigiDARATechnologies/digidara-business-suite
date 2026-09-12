"""Regression test for a lead-scoring rubric gap found analyzing real calls
(org 13, calls 54 and 56): customers who asked several engaged, substantive
questions but ended the call politely without a firm date were scored
"cold" (20-49) even though the rubric's own "warm" bucket ("showed genuine
interest, asked detailed questions... no firm date yet") describes them
more accurately than "cold" ("lukewarm, hesitant, needs more convincing").
This is a soft, LLM-judgment prompt change, not a deterministic code fix --
its real effect can only be confirmed by monitoring future real calls, not
asserted by a test. This test only guards the clarifying rubric language
against being silently removed."""

import datetime
import unittest
from unittest.mock import MagicMock, patch

from app.services import groq_service
from app.services.groq_service import ANALYSIS_PROMPT, _current_date_context, analyze_conversation


class LeadScoringRubricTests(unittest.TestCase):
    def test_rubric_does_not_default_engaged_no_commitment_calls_to_cold(self):
        self.assertIn(
            'Do not default to "cold" just because the call ended without a firm date',
            ANALYSIS_PROMPT,
        )
        self.assertIn("Reserve \"cold\" for calls where the customer actually showed hesitation", ANALYSIS_PROMPT)


class CurrentDateContextTests(unittest.TestCase):
    """Regression tests for a real bug found analyzing a live call batch:
    3 of 9 calls got a followup_date roughly two years in the past
    (2024-06-10, 2024-06-14, 2024-09-01, when the calls actually happened in
    August 2026), because the analysis prompt never told the model what
    "today" actually is -- so any relative date the customer mentioned was
    pure hallucination."""

    def test_includes_the_real_current_date_in_iso_format(self):
        fixed_today = datetime.date(2026, 8, 25)
        context = _current_date_context(fixed_today)
        self.assertIn("2026-08-25", context)

    def test_defaults_to_the_actual_today_when_not_given(self):
        context = _current_date_context()
        self.assertIn(datetime.date.today().isoformat(), context)

    def test_analyze_conversation_prepends_the_date_context_to_the_system_prompt(self):
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content="{}"))
        ]
        with patch.object(groq_service, "client", fake_client):
            analyze_conversation("assistant: hi\nuser: call me next week")
        sent_messages = fake_client.chat.completions.create.call_args.kwargs["messages"]
        system_message = sent_messages[0]["content"]
        self.assertIn("Today's real date is", system_message)
        self.assertIn(ANALYSIS_PROMPT, system_message)
        self.assertEqual(datetime.date.today().isoformat(), sent_messages[0]["content"].split("Today's real date is ")[1][:10])


if __name__ == "__main__":
    unittest.main()
