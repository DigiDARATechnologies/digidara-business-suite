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
from app.services.groq_service import ANALYSIS_PROMPT, _current_date_context, analyze_conversation, generate_response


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


class PlaygroundOpenAIFallbackTests(unittest.TestCase):
    """Voice AI bug tracker: "AI Playground is not working... responds with
    'AI response simulation: Please configure GROQ_API_KEY.'" GROQ_API_KEY
    has never been configured for this deployment (not even in
    .env.example), but OPENAI_API_KEY always has been, and every real phone
    call already runs entirely on OpenAI. analyze_conversation() already
    falls back to OpenAI when Groq is unavailable; generate_response()
    (used by the Playground) previously did not."""

    def test_falls_back_to_openai_when_groq_is_not_configured(self):
        fake_response = MagicMock()
        fake_response.raise_for_status = MagicMock()
        fake_response.json.return_value = {
            "choices": [{"message": {"content": "A real reply about the course."}}]
        }
        fake_http = MagicMock()
        fake_http.__enter__.return_value.post.return_value = fake_response
        with patch.object(groq_service, "_is_mock", True), \
             patch.dict("os.environ", {"OPENAI_API_KEY": "sk-test-key"}), \
             patch("httpx.Client", return_value=fake_http):
            reply = generate_response("Sell the AI course.", "What are the fees?")
        self.assertEqual(reply, "A real reply about the course.")
        self.assertNotIn("simulation", reply.lower())

    def test_still_shows_the_simulation_message_when_neither_provider_is_configured(self):
        with patch.object(groq_service, "_is_mock", True), \
             patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
            reply = generate_response("Sell the AI course.", "What are the fees?")
        self.assertEqual(reply, "AI response simulation: Please configure GROQ_API_KEY.")

    def test_an_openai_side_failure_is_logged_not_swallowed_silently(self):
        """Real incident (2026-09-22): the Playground showed the simulation
        message while OpenAI was actually configured and reachable --
        OpenAI itself was returning 429 Too Many Requests. That failure was
        previously silent, indistinguishable in the logs from Groq simply
        being unconfigured. Confirms the real exception now reaches stdout
        (where the deployed container's logs come from) before falling
        back to the friendly message."""

        def _boom(_messages):
            raise RuntimeError("429 Too Many Requests")

        with patch.object(groq_service, "_is_mock", True), \
             patch.object(groq_service, "_chat_completion_via_openai", side_effect=_boom), \
             patch("builtins.print") as fake_print:
            reply = generate_response("Sell the AI course.", "What are the fees?")
        self.assertEqual(reply, "AI response simulation: Please configure GROQ_API_KEY.")
        logged = " ".join(str(call) for call in fake_print.call_args_list)
        self.assertIn("429 Too Many Requests", logged)

    def test_uses_groq_directly_when_it_is_configured_not_the_openai_fallback(self):
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content="A Groq-generated reply."))
        ]
        with patch.object(groq_service, "_is_mock", False), patch.object(groq_service, "client", fake_client), \
             patch("httpx.Client") as fake_httpx:
            reply = generate_response("Sell the AI course.", "What are the fees?")
        self.assertEqual(reply, "A Groq-generated reply.")
        self.assertEqual(
            fake_client.chat.completions.create.call_args.kwargs["model"],
            "openai/gpt-oss-20b",
        )
        fake_httpx.assert_not_called()


if __name__ == "__main__":
    unittest.main()
