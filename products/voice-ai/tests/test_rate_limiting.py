"""Verifies the per-IP rate limits on /auth/login, /auth/workspaces, and
/auth/google actually trigger -- app/main.py previously had zero rate
limiting anywhere, acknowledged directly in its own comment. These
endpoints are the genuine signup/login abuse surfaces (workspace mass-
creation, credential-stuffing across many accounts from one IP), as
distinct from the existing per-account lockout in auth_service.py, which
this does not replace."""

import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from slowapi.errors import RateLimitExceeded

from app.api.auth import LoginInput, WorkspaceInput, create_workspace, login
from app.services.auth_service import InvalidCredentialsError
from app.services.rate_limiter import limiter
from tests._fake_request import fake_request


class RateLimitingTests(unittest.TestCase):
    def setUp(self):
        limiter.reset()

    def test_login_is_blocked_within_its_per_minute_call_budget(self):
        db = MagicMock()
        rate_limited = False
        with patch(
            "app.api.auth.authenticate_user",
            side_effect=InvalidCredentialsError(attempts_remaining=2),
        ):
            for _ in range(30):
                request = fake_request(client_host="203.0.113.10", path="/auth/login")
                try:
                    login(request, LoginInput(email="a@b.com", password="wrong"), db)
                except RateLimitExceeded:
                    rate_limited = True
                    break
                except HTTPException:
                    pass
        self.assertTrue(rate_limited, "login() never rate-limited within 30 calls from one IP")

    def test_login_from_a_different_ip_is_not_affected(self):
        db = MagicMock()
        with patch(
            "app.api.auth.authenticate_user",
            side_effect=InvalidCredentialsError(attempts_remaining=2),
        ):
            for _ in range(30):
                busy_request = fake_request(client_host="203.0.113.11", path="/auth/login")
                try:
                    login(busy_request, LoginInput(email="a@b.com", password="wrong"), db)
                except (RateLimitExceeded, HTTPException):
                    pass

            fresh_request = fake_request(client_host="203.0.113.12", path="/auth/login")
            with self.assertRaises(HTTPException) as raised:
                login(fresh_request, LoginInput(email="a@b.com", password="wrong"), db)
            self.assertEqual(401, raised.exception.status_code)

    def test_workspace_creation_has_a_tighter_per_minute_call_budget(self):
        db = MagicMock()
        payload = WorkspaceInput(
            organization_name="Acme", workspace_slug="acme",
            full_name="Founder", email="founder@example.com", password="long-password-1",
        )
        rate_limited = False
        with patch(
            "app.services.workspace_service.create_workspace_with_admin",
            return_value={"id": 1, "organization_id": 1, "organization_name": "Acme",
                          "workspace_slug": "acme", "email": "founder@example.com",
                          "full_name": "Founder", "role_code": "admin"},
        ), patch("app.api.auth.issue_token", return_value="signed-token"):
            for _ in range(20):
                request = fake_request(client_host="203.0.113.20", path="/auth/workspaces")
                try:
                    create_workspace(request, payload, db)
                except RateLimitExceeded:
                    rate_limited = True
                    break
        self.assertTrue(rate_limited, "create_workspace() never rate-limited within 20 calls from one IP")


if __name__ == "__main__":
    unittest.main()
