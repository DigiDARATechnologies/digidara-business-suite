import os
import unittest
from contextlib import ExitStack
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-startup-secret-key-at-least-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-startup-jwt-key-at-least-32-bytes"

import app as app_module
from extensions import db
from models import Role, Tenant
from prepare_database import prepare_database


class StartupSchemaTest(unittest.TestCase):
    def test_app_start_does_not_run_schema_or_seed_helpers(self):
        helpers = (
            "ensure_tenant_columns", "ensure_company_settings_columns",
            "ensure_lead_columns", "ensure_campaign_columns",
            "ensure_lead_integration_columns", "ensure_task_planning_columns",
            "ensure_user_access_columns", "ensure_customer_conversion_rules",
            "ensure_ai_chat_columns", "ensure_ai_followup_columns",
            "ensure_role_permissions",
        )
        with ExitStack() as stack:
            stack.enter_context(patch.object(db, "create_all", side_effect=AssertionError("DDL at boot")))
            for name in helpers:
                stack.enter_context(patch.object(app_module, name, side_effect=AssertionError(f"{name} at boot")))
            app = app_module.create_app()
            self.assertEqual(app.test_client().get("/api/health").status_code, 200)

    def test_explicit_preparation_creates_defaults(self):
        app = app_module.create_app()
        prepare_database(app)
        prepare_database(app)
        with app.app_context():
            self.assertIsNotNone(db.session.get(Tenant, 1))
            self.assertEqual(Role.query.filter_by(tenant_id=1, key="admin").count(), 1)
            self.assertEqual(Role.query.filter_by(tenant_id=1, key="staff").count(), 1)

    def test_mysql_start_only_validates_schema(self):
        with patch.object(app_module, "is_sqlite", return_value=False), \
             patch.object(app_module, "validate_mysql_schema") as validate, \
             patch.object(app_module, "ensure_user_access_columns", side_effect=AssertionError("DDL at boot")), \
             patch.object(app_module, "ensure_lead_integration_columns", side_effect=AssertionError("DDL at boot")), \
             patch.object(app_module, "ensure_ai_chat_columns", side_effect=AssertionError("DDL at boot")), \
             patch.object(app_module, "ensure_role_permissions", side_effect=AssertionError("DDL at boot")):
            app_module.create_app()
            validate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
