import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.routing import APIRoute

from app.api.auth import current_admin, current_user
from app.main import app


# Routers whose every route must require full current_admin -- current_user
# (any active role, including 'agent') must never be sufficient here.
ADMIN_ONLY_PATH_PREFIXES = (
    "/billing", "/admin", "/organizations", "/integrations",
    "/system", "/organization-knowledge-base", "/provisioning",
)

PUBLIC_HTTP_PATHS = {
    "/",
    "/auth/status",
    "/auth/bootstrap-admin",
    "/auth/workspaces",
    "/auth/login",
    "/auth/google",
    "/voice/audio/{filename}",
    "/voice/welcome",
    "/voice/respond",
    "/api/plivo/language-prompt.mp3",
    "/api/plivo/language-prompt-v2.wav",
    "/api/plivo/inbound",
    "/api/plivo/answer",
    "/api/plivo/language-select",
    "/api/plivo/ring",
    "/api/plivo/hangup",
    "/api/plivo/recording",
    "/api/plivo/stream-status",
    "/api/plivo/fallback",
    "/api/plivo/compliance-webhook",
    "/billing/webhook",
}


def _dependency_callables(route: APIRoute):
    return {dependency.call for dependency in route.dependant.dependencies}


class AuthenticationCoverageTests(unittest.TestCase):
    def test_current_admin_rejects_missing_bearer_token(self):
        with self.assertRaises(HTTPException) as raised:
            current_admin(authorization=None, db=MagicMock())
        self.assertEqual(401, raised.exception.status_code)

    def test_current_admin_rejects_invalid_bearer_token(self):
        with patch("app.api.auth.decode_token", side_effect=ValueError("bad token")):
            with self.assertRaises(HTTPException) as raised:
                current_admin(authorization="Bearer invalid", db=MagicMock())
        self.assertEqual(401, raised.exception.status_code)

    def _db_with_user(self, role_code: str, is_active: bool = True):
        db = MagicMock()
        cursor = MagicMock()
        db.cursor.return_value = cursor
        cursor.fetchone.return_value = {
            "id": 1, "organization_id": 42, "email": "a@b.com", "full_name": "A",
            "role_code": role_code, "is_active": is_active,
            "organization_name": "Acme", "workspace_slug": "acme",
        }
        return db

    def test_current_user_accepts_admin_role(self):
        db = self._db_with_user("admin")
        with patch("app.api.auth.decode_token", return_value={"sub": 1, "organization_id": 42}):
            user = current_user(authorization="Bearer token", db=db)
        self.assertEqual("admin", user["role_code"])

    def test_current_user_accepts_agent_role(self):
        db = self._db_with_user("agent")
        with patch("app.api.auth.decode_token", return_value={"sub": 1, "organization_id": 42}):
            user = current_user(authorization="Bearer token", db=db)
        self.assertEqual("agent", user["role_code"])

    def test_current_user_rejects_unknown_role(self):
        db = self._db_with_user("guest")
        with patch("app.api.auth.decode_token", return_value={"sub": 1, "organization_id": 42}):
            with self.assertRaises(HTTPException) as raised:
                current_user(authorization="Bearer token", db=db)
        self.assertEqual(403, raised.exception.status_code)

    def test_current_user_rejects_inactive_account(self):
        db = self._db_with_user("agent", is_active=False)
        with patch("app.api.auth.decode_token", return_value={"sub": 1, "organization_id": 42}):
            with self.assertRaises(HTTPException) as raised:
                current_user(authorization="Bearer token", db=db)
        self.assertEqual(403, raised.exception.status_code)

    def test_current_admin_rejects_agent_role(self):
        db = self._db_with_user("agent")
        with patch("app.api.auth.decode_token", return_value={"sub": 1, "organization_id": 42}):
            with self.assertRaises(HTTPException) as raised:
                current_admin(authorization="Bearer token", db=db)
        self.assertEqual(403, raised.exception.status_code)

    def test_every_application_http_route_is_authenticated_or_explicitly_public(self):
        """Every non-public route must require at least current_user (any
        active team member) or the stricter current_admin."""
        uncovered = []
        for route in app.routes:
            if not isinstance(route, APIRoute):
                continue
            if route.path in PUBLIC_HTTP_PATHS:
                continue
            deps = _dependency_callables(route)
            if current_admin not in deps and current_user not in deps:
                uncovered.append(f"{','.join(sorted(route.methods or []))} {route.path}")
        self.assertEqual([], uncovered, f"Routes missing authentication: {uncovered}")

    def test_public_provider_and_onboarding_routes_do_not_require_admin_token(self):
        protected_public_paths = []
        for route in app.routes:
            if not isinstance(route, APIRoute) or route.path not in PUBLIC_HTTP_PATHS:
                continue
            deps = _dependency_callables(route)
            if current_admin in deps or current_user in deps:
                protected_public_paths.append(route.path)
        self.assertEqual([], protected_public_paths)

    def test_admin_only_routers_never_downgrade_to_current_user_only(self):
        """Settings-adjacent routers (billing, team, integrations, security,
        audit logs, org management) must require full current_admin --
        current_user alone (e.g. an 'agent' role) must never be sufficient,
        even if a route also happens to accept current_user for some reason."""
        downgraded = []
        for route in app.routes:
            if not isinstance(route, APIRoute) or route.path in PUBLIC_HTTP_PATHS:
                continue
            if not any(route.path.startswith(prefix) for prefix in ADMIN_ONLY_PATH_PREFIXES):
                continue
            if current_admin not in _dependency_callables(route):
                downgraded.append(f"{','.join(sorted(route.methods or []))} {route.path}")
        self.assertEqual([], downgraded, f"Admin-only routes not requiring current_admin: {downgraded}")


if __name__ == "__main__":
    unittest.main()
