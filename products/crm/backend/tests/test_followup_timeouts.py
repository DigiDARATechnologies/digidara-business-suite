import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from flask import Flask

from services.ai_service import generate_followup_message
from services.email_service import send_email


class FollowupTimeoutTests(unittest.TestCase):
    def test_llm_timeout_falls_back_to_approved_template(self):
        app = Flask(__name__)
        app.config.update(GROQ_API_KEY="test-key", GROQ_MODEL="test-model")
        lead = SimpleNamespace(
            name="Test Lead", tag="hot", status="new", source="test", service="Course",
            ai_score=80, ai_reason="test", assigned_user=None, notes="Interested",
        )
        settings = SimpleNamespace(ai_followup_llm_model="test-model")
        groq_client = MagicMock()
        groq_client.chat.completions.create.side_effect = TimeoutError("provider timed out")
        groq_factory = MagicMock(return_value=groq_client)
        with app.app_context(), patch.dict(sys.modules, {"groq": SimpleNamespace(Groq=groq_factory)}):
            result = generate_followup_message(lead, "", settings, template_body="Approved text")
        groq_factory.assert_called_once_with(api_key="test-key", timeout=30.0)
        self.assertEqual(result["message"], "Approved text")
        self.assertEqual(result["status"], "fallback")

    def test_smtp_timeout_returns_failure_instead_of_hanging(self):
        smtp = MagicMock()
        smtp.return_value.__enter__.return_value.sendmail.side_effect = TimeoutError("SMTP timed out")
        with patch("services.email_service.email_credentials", return_value=("smtp.example", "sender@example.com", "password", 587, True)), patch(
            "services.email_service.smtplib.SMTP", smtp
        ):
            result = send_email("recipient@example.com", "Subject", "<p>Body</p>")
        smtp.assert_called_once_with("smtp.example", 587, timeout=30)
        self.assertFalse(result["ok"])
        self.assertIn("timed out", result["error"])


if __name__ == "__main__":
    unittest.main()
