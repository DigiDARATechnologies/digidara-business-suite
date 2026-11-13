import sys
import smtplib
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

    def test_gmail_starttls_disconnect_retries_with_implicit_tls(self):
        smtp = MagicMock()
        smtp.return_value.__enter__.return_value.starttls.side_effect = smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        smtp_ssl = MagicMock()
        with patch("services.email_service.email_credentials", return_value=("smtp.gmail.com", "sender@gmail.com", "password", 587, True)), patch(
            "services.email_service.smtplib.SMTP", smtp
        ), patch(
            "services.email_service.smtplib.SMTP_SSL", smtp_ssl
        ):
            result = send_email("recipient@example.com", "Subject", "<p>Body</p>")
        self.assertTrue(result["ok"])
        self.assertTrue(result["fallback"])
        self.assertEqual(result["smtp_port"], 465)
        smtp_ssl.assert_called_once()

    def test_gmail_both_transport_connections_fail_with_actionable_error(self):
        smtp = MagicMock()
        smtp.return_value.__enter__.return_value.starttls.side_effect = smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        smtp_ssl = MagicMock(side_effect=TimeoutError("blocked"))
        with patch("services.email_service.email_credentials", return_value=("smtp.gmail.com", "sender@gmail.com", "password", 587, True)), patch(
            "services.email_service.smtplib.SMTP", smtp
        ), patch(
            "services.email_service.smtplib.SMTP_SSL", smtp_ssl
        ):
            result = send_email("recipient@example.com", "Subject", "<p>Body</p>")
        self.assertFalse(result["ok"])
        self.assertIn("Gmail app password", result["error"])
        self.assertIn("ports 587 or 465", result["error"])

    def test_gmail_disconnect_during_send_is_not_retried(self):
        smtp = MagicMock()
        smtp.return_value.__enter__.return_value.sendmail.side_effect = smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        smtp_ssl = MagicMock()
        with patch("services.email_service.email_credentials", return_value=("smtp.gmail.com", "sender@gmail.com", "password", 587, True)), patch(
            "services.email_service.smtplib.SMTP", smtp
        ), patch(
            "services.email_service.smtplib.SMTP_SSL", smtp_ssl
        ):
            result = send_email("recipient@example.com", "Subject", "<p>Body</p>")
        self.assertFalse(result["ok"])
        smtp_ssl.assert_not_called()

    def test_port_465_uses_implicit_tls(self):
        smtp_ssl = MagicMock()
        with patch("services.email_service.email_credentials", return_value=("smtp.gmail.com", "sender@gmail.com", "password", 465, True)), patch(
            "services.email_service.smtplib.SMTP_SSL", smtp_ssl
        ):
            result = send_email("recipient@example.com", "Subject", "<p>Body</p>")
        self.assertTrue(result["ok"])
        smtp_ssl.assert_called_once()
        smtp_ssl.return_value.__enter__.return_value.starttls.assert_not_called()


if __name__ == "__main__":
    unittest.main()
