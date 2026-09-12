"""Tests for signup abuse controls: disposable-email blocking and CAPTCHA
verification plumbing added because open workspace registration had no
bot/abuse prevention at all (see TECHNICAL_DEBT.md)."""

import os
import unittest
from unittest.mock import MagicMock, patch

from app.services import signup_abuse_service as abuse


class RejectDisposableEmailTests(unittest.TestCase):
    def test_rejects_a_known_disposable_domain(self):
        with self.assertRaises(abuse.DisposableEmailError):
            abuse.reject_disposable_email("someone@mailinator.com")

    def test_is_case_and_whitespace_insensitive(self):
        with self.assertRaises(abuse.DisposableEmailError):
            abuse.reject_disposable_email("  Someone@MAILINATOR.com  ")

    def test_allows_an_ordinary_domain(self):
        abuse.reject_disposable_email("someone@example.com")  # must not raise


class VerifyCaptchaTests(unittest.TestCase):
    def test_is_a_noop_when_nothing_is_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            abuse.verify_captcha(None)  # must not raise
            abuse.verify_captcha("any-token")  # must not raise

    def test_missing_token_is_rejected_when_recaptcha_is_configured(self):
        with patch.dict(os.environ, {"RECAPTCHA_SECRET_KEY": "secret"}, clear=True):
            with self.assertRaises(abuse.CaptchaVerificationError):
                abuse.verify_captcha(None)

    def test_valid_token_passes_recaptcha_verification(self):
        response = MagicMock()
        response.json.return_value = {"success": True}
        with patch.dict(os.environ, {"RECAPTCHA_SECRET_KEY": "secret"}, clear=True):
            with patch.object(abuse.requests, "post", return_value=response) as post:
                abuse.verify_captcha("real-token")  # must not raise
        post.assert_called_once_with(
            abuse._RECAPTCHA_VERIFY_URL,
            data={"secret": "secret", "response": "real-token"},
            timeout=5,
        )

    def test_failed_verification_is_rejected(self):
        response = MagicMock()
        response.json.return_value = {"success": False}
        with patch.dict(os.environ, {"RECAPTCHA_SECRET_KEY": "secret"}, clear=True):
            with patch.object(abuse.requests, "post", return_value=response):
                with self.assertRaises(abuse.CaptchaVerificationError):
                    abuse.verify_captcha("bad-token")

    def test_prefers_turnstile_url_when_only_turnstile_is_configured(self):
        response = MagicMock()
        response.json.return_value = {"success": True}
        with patch.dict(os.environ, {"TURNSTILE_SECRET_KEY": "ts-secret"}, clear=True):
            with patch.object(abuse.requests, "post", return_value=response) as post:
                abuse.verify_captcha("real-token")
        post.assert_called_once_with(
            abuse._TURNSTILE_VERIFY_URL,
            data={"secret": "ts-secret", "response": "real-token"},
            timeout=5,
        )

    def test_verification_service_error_is_wrapped(self):
        import requests

        with patch.dict(os.environ, {"RECAPTCHA_SECRET_KEY": "secret"}, clear=True):
            with patch.object(
                abuse.requests, "post", side_effect=requests.RequestException("boom")
            ):
                with self.assertRaises(abuse.CaptchaVerificationError):
                    abuse.verify_captcha("real-token")


if __name__ == "__main__":
    unittest.main()
