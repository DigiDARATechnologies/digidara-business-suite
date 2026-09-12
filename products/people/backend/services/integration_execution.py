"""Explicit supported execution paths. No provider framework or secret fallback."""
import json

from services.integration_config import (IntegrationError, LEGACY_SOURCE, integration,
                                         legacy_hikcentral_owner, resolve_legacy_pg_config,
                                         validate_config)


def owned_hikcentral_id(conn, tenant_id=None):
    owner = legacy_hikcentral_owner(conn, tenant_id)
    if not owner:
        raise IntegrationError('INTEGRATION_UNAVAILABLE', 403)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT id FROM tenant_integrations WHERE tenant_id=%s
                          AND integration_type='hikcentral' AND secret_ref=%s""",
                       (owner['id'], LEGACY_SOURCE))
        row = cursor.fetchone()
        if not row:
            raise IntegrationError('INTEGRATION_UNAVAILABLE', 403)
        return owner['id'], row['id']
    finally:
        cursor.close()


def prepare_hikcentral(conn, tenant_id, integration_id):
    # Hold config stable until attendance and the caller's job completion commit.
    row = integration(conn, tenant_id, integration_id, lock=True)
    if (row['integration_type'] != 'hikcentral' or row['provider'] != 'hikcentral_postgres'
            or not row['enabled'] or row['status'] != 'READY' or row['secret_ref'] != LEGACY_SOURCE):
        raise IntegrationError('INTEGRATION_UNAVAILABLE', 403)
    config = row['config_json']
    validate_config('hikcentral', json.loads(config) if isinstance(config, str) else config)
    return resolve_legacy_pg_config(conn, tenant_id)[1]


def execute_integration(conn, tenant_id, integration_id, operation):
    row = integration(conn, tenant_id, integration_id)
    if not row['enabled']:
        raise IntegrationError('INTEGRATION_UNAVAILABLE', 403)
    if row['integration_type'] == 'hikcentral' and operation == 'sync_attendance':
        prepare_hikcentral(conn, tenant_id, integration_id)
        from services.sync_service import HikCentralSync
        success, summary = HikCentralSync().sync_data(owner_tenant_id=tenant_id,
                                                      connection=conn, integration_id=integration_id)
        if not success:
            raise IntegrationError('INTEGRATION_EXECUTION_FAILED', 503)
        return summary
    # WhatsApp stays blocked even with verified tenant destinations. No I/O or recipient fallback.
    if row['integration_type'] == 'whatsapp':
        raise IntegrationError('OUTBOUND_DISABLED', 403)
    raise IntegrationError('OPERATION_NOT_SUPPORTED')
