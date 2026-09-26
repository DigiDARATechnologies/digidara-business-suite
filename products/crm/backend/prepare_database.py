"""Explicit CRM schema preparation. Run during setup or a reviewed upgrade, not at boot."""
import os

os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"

from app import (
    create_app,
    ensure_ai_chat_columns,
    ensure_ai_followup_columns,
    ensure_campaign_columns,
    ensure_company_settings_columns,
    ensure_customer_conversion_rules,
    ensure_lead_columns,
    ensure_lead_integration_columns,
    ensure_role_permissions,
    ensure_task_planning_columns,
    ensure_tenant_columns,
    ensure_user_access_columns,
    is_sqlite,
)
from extensions import db
from services.ai_followup_service import seed_sequence_templates


def prepare_database(app):
    """Apply legacy compatibility upgrades and seed defaults once, explicitly."""
    if is_sqlite(app):
        with app.app_context():
            db.create_all()
        ensure_tenant_columns(app)
        ensure_company_settings_columns(app)
        ensure_lead_columns(app)
        ensure_campaign_columns(app)
        ensure_lead_integration_columns(app)
        ensure_task_planning_columns(app)
        ensure_user_access_columns(app)
        ensure_customer_conversion_rules(app)
    else:
        # Apply MySQL schema.sql and versioned migrations before this command.
        ensure_tenant_columns(app)
        ensure_lead_integration_columns(app)
        ensure_user_access_columns(app)
    ensure_ai_chat_columns(app)
    ensure_ai_followup_columns(app)
    ensure_role_permissions(app)
    with app.app_context():
        seed_sequence_templates()
        db.session.commit()


if __name__ == "__main__":
    prepare_database(create_app())
    print("CRM database preparation completed.")
