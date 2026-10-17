import os
import unittest
from app.services import entitlement_service
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api.auth import WorkspaceInput, create_workspace
from app.services import workspace_service
from tests._fake_request import fake_request


class WorkspaceProvisioningTests(unittest.TestCase):
    def test_new_workspace_and_first_admin_are_committed_together(self):
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.return_value = None

        def execute(sql, _params):
            if "INSERT INTO tenants" in sql:
                cursor.lastrowid = 41
            elif "INSERT INTO app_users" in sql:
                cursor.lastrowid = 73

        cursor.execute.side_effect = execute
        with patch.object(workspace_service, "hash_password", return_value="hash"):
            user = workspace_service.create_workspace_with_admin(
                db,
                tenant_name="Example Company",
                workspace_slug="example-company",
                admin_name="First Admin",
                admin_email="ADMIN@example.com",
                admin_password="not-stored-plaintext",
            )

        self.assertEqual(41, user["tenant_id"])
        self.assertEqual(73, user["id"])
        self.assertEqual("admin@example.com", user["email"])
        self.assertEqual("example-company", user["workspace_slug"])
        statements = cursor.execute.call_args_list
        self.assertIn("INSERT INTO tenants", statements[1].args[0])
        # BUG-017: a new workspace starts a real, bounded trial
        self.assertIn("current_period_end", statements[1].args[0])
        self.assertEqual(
            ("Example Company", "example-company", entitlement_service.new_workspace_status(), 14, 100, 30), statements[1].args[1]
        )
        self.assertIn("INSERT INTO app_users", statements[2].args[0])
        self.assertEqual(41, statements[2].args[1][0])
        self.assertIn("INSERT INTO tenant_memberships", statements[3].args[0])
        self.assertEqual((73, 41), statements[3].args[1])
        self.assertIn("workspace_created", statements[4].args[0])
        db.commit.assert_called_once()
        db.rollback.assert_not_called()

    def test_empty_preprovisioned_workspace_can_be_claimed_only_when_the_operator_allows_it(self):
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.side_effect = [{"id": 9}, {"total": 0}]
        cursor.lastrowid = 22
        with patch.object(workspace_service, "hash_password", return_value="hash"),              patch.dict(os.environ, {"WORKSPACE_CLAIMABLE_SLUGS": "Other, CLAIMED"}):
            user = workspace_service.create_workspace_with_admin(
                db,
                tenant_name="Claimed Workspace",
                workspace_slug="claimed",
                admin_name="Admin",
                admin_email="admin@example.com",
                admin_password="password-value",
            )

        self.assertEqual(9, user["tenant_id"])
        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(any("UPDATE tenants" in sql for sql in statements))
        self.assertFalse(any("INSERT INTO tenants" in sql for sql in statements))

    def test_an_empty_existing_workspace_is_not_claimable_by_default(self):
        # BUG-010: open signup could take over and rename any empty workspace
        for allowed in ("", "someone-else", " , "):
            with self.subTest(claimable=allowed):
                db = MagicMock()
                cursor = db.cursor.return_value
                cursor.fetchone.side_effect = [{"id": 9}, {"total": 0}]
                with patch.object(workspace_service, "hash_password", return_value="hash"),                      patch.dict(os.environ, {"WORKSPACE_CLAIMABLE_SLUGS": allowed}):
                    with self.assertRaises(workspace_service.WorkspaceConflictError):
                        workspace_service.create_workspace_with_admin(
                            db, tenant_name="Hijacked", workspace_slug="claimed", admin_name="Mallory",
                            admin_email="mallory@example.com", admin_password="password-value",
                        )
                statements = [call.args[0] for call in cursor.execute.call_args_list]
                self.assertFalse(any("UPDATE tenants" in sql or "INSERT INTO app_users" in sql for sql in statements))
                db.rollback.assert_called_once()
                db.commit.assert_not_called()

    def test_populated_workspace_conflict_rolls_back(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.side_effect = [{"id": 9}, {"total": 1}]
        with patch.dict(os.environ, {"WORKSPACE_CLAIMABLE_SLUGS": "existing"}),              self.assertRaises(workspace_service.WorkspaceConflictError):
            workspace_service.create_workspace_with_admin(
                db,
                tenant_name="Existing",
                workspace_slug="existing",
                admin_name="Admin",
                admin_email="admin@example.com",
                admin_password="password-value",
            )
        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    def test_public_workspace_endpoint_does_not_require_operator_key(self):
        payload = WorkspaceInput(
            tenant_name="Example Company",
            workspace_slug="example-company",
            full_name="First Admin",
            email="admin@example.com",
            password="long-password",
        )
        user = {
            "id": 7,
            "tenant_id": 41,
            "tenant_name": "Example Company",
            "workspace_slug": "example-company",
            "email": "admin@example.com",
            "full_name": "First Admin",
            "role_code": "admin",
        }
        with (
            patch.object(
                workspace_service, "create_workspace_with_admin", return_value=user
            ) as provision,
            patch("app.api.auth.issue_token", return_value="signed-token"),
            patch("app.api.auth._require_bootstrap_key") as require_key,
        ):
            response = create_workspace(fake_request(), payload, db=MagicMock())

        self.assertEqual("signed-token", response["token"])
        provision.assert_called_once()
        require_key.assert_not_called()

    def test_public_workspace_endpoint_returns_signed_admin_session(self):
        payload = WorkspaceInput(
            tenant_name="Example Company",
            workspace_slug="example-company",
            full_name="First Admin",
            email="admin@example.com",
            password="long-password",
        )
        user = {
            "id": 7,
            "tenant_id": 41,
            "tenant_name": "Example Company",
            "workspace_slug": "example-company",
            "email": "admin@example.com",
            "full_name": "First Admin",
            "role_code": "admin",
        }
        with (
            patch.object(
                workspace_service, "create_workspace_with_admin", return_value=user
            ) as provision,
            patch("app.api.auth.issue_token", return_value="signed-token"),
        ):
            response = create_workspace(fake_request(), payload, db=MagicMock())

        self.assertEqual("signed-token", response["token"])
        self.assertEqual("example-company", response["user"]["workspace_slug"])
        provision.assert_called_once()


    def test_public_workspace_endpoint_rejects_a_disposable_email(self):
        payload = WorkspaceInput(
            tenant_name="Example Company",
            workspace_slug="example-company",
            full_name="First Admin",
            email="admin@mailinator.com",
            password="long-password",
        )
        with patch.object(
            workspace_service, "create_workspace_with_admin"
        ) as provision:
            with self.assertRaises(HTTPException) as ctx:
                create_workspace(fake_request(), payload, db=MagicMock())
        self.assertEqual(400, ctx.exception.status_code)
        provision.assert_not_called()

    def test_public_workspace_endpoint_enforces_captcha_once_configured(self):
        payload = WorkspaceInput(
            tenant_name="Example Company",
            workspace_slug="example-company",
            full_name="First Admin",
            email="admin@example.com",
            password="long-password",
        )
        with patch.dict(os.environ, {"RECAPTCHA_SECRET_KEY": "secret"}, clear=True):
            with patch.object(
                workspace_service, "create_workspace_with_admin"
            ) as provision:
                with self.assertRaises(HTTPException) as ctx:
                    create_workspace(fake_request(), payload, db=MagicMock())
        self.assertEqual(400, ctx.exception.status_code)
        provision.assert_not_called()


if __name__ == "__main__":
    unittest.main()
