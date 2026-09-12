"""Tenant-scoped identities. Callers own transactions; no inferred associations."""
import re

from services.integration_config import IntegrationError, integration, object_fields, boolean


def normalize_external_id(value):
    # Integers use their exact decimal representation; strings retain leading zeros/case.
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or len(value) > 128:
        raise IntegrationError('INVALID_EXTERNAL_ID')
    value = value.strip(' ')
    if not re.fullmatch(r'[!-~]{1,128}', value):
        raise IntegrationError('INVALID_EXTERNAL_ID')
    return value


def employee_type(value):
    if value != 'employee':
        raise IntegrationError('INVALID_ENTITY_TYPE')
    return value


def mapping_integration(conn, tenant_id, integration_id, lock=False):
    row = integration(conn, tenant_id, integration_id, lock=lock)
    if row['integration_type'] != 'hikcentral' or row['provider'] != 'hikcentral_postgres':
        raise IntegrationError('MAPPING_NOT_SUPPORTED')
    return row


def public_mapping(row):
    return {**{key: row[key] for key in
               ('id', 'integration_id', 'entity_type', 'external_id', 'local_entity_id')},
            'enabled': bool(row['enabled'])}


def list_mappings(conn, tenant_id, integration_id):
    mapping_integration(conn, tenant_id, integration_id)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT * FROM tenant_integration_mappings
                          WHERE tenant_id=%s AND integration_id=%s ORDER BY id''',
                       (tenant_id, integration_id))
        return [public_mapping(row) for row in cursor.fetchall()]
    finally:
        cursor.close()


def save_mapping(conn, tenant_id, actor, integration_id, payload, mapping_id=None):
    mapping_integration(conn, tenant_id, integration_id, lock=True)
    object_fields(payload, {'entity_type', 'external_id', 'local_entity_id', 'enabled'})
    cursor = conn.cursor(dictionary=True)
    try:
        previous = {}
        if mapping_id is not None:
            cursor.execute('''SELECT * FROM tenant_integration_mappings
                              WHERE id=%s AND tenant_id=%s AND integration_id=%s FOR UPDATE''',
                           (mapping_id, tenant_id, integration_id))
            previous = cursor.fetchone()
            if not previous:
                raise IntegrationError('NOT_FOUND', 404)
        kind = employee_type(payload.get('entity_type', previous.get('entity_type', 'employee')))
        external = normalize_external_id(payload.get('external_id', previous.get('external_id')))
        local = payload.get('local_entity_id', previous.get('local_entity_id'))
        if type(local) is not int or local <= 0:
            raise IntegrationError('INVALID_EMPLOYEE')
        cursor.execute('SELECT id FROM employees WHERE tenant_id=%s AND id=%s FOR SHARE', (tenant_id, local))
        if not cursor.fetchone():
            raise IntegrationError('INVALID_EMPLOYEE')
        enabled = boolean(payload.get('enabled', bool(previous.get('enabled', True))))
        if mapping_id is None:
            cursor.execute('''INSERT INTO tenant_integration_mappings
                              (tenant_id,integration_id,entity_type,external_id,local_entity_id,enabled,created_by,updated_by)
                              VALUES (%s,%s,%s,%s,%s,%s,%s,%s)''',
                           (tenant_id, integration_id, kind, external, local, enabled, actor, actor))
            return cursor.lastrowid
        cursor.execute('''UPDATE tenant_integration_mappings SET entity_type=%s,external_id=%s,
                          local_entity_id=%s,enabled=%s,updated_by=%s
                          WHERE id=%s AND tenant_id=%s AND integration_id=%s''',
                       (kind, external, local, enabled, actor, mapping_id, tenant_id, integration_id))
        return mapping_id
    finally:
        cursor.close()


def resolve(conn, tenant_id, integration_id, entity_type, external_id):
    mapping_integration(conn, tenant_id, integration_id)
    kind, external = employee_type(entity_type), normalize_external_id(external_id)
    cursor = conn.cursor(dictionary=True)
    try:
        # Lock the association through attendance commit; a concurrent admin edit waits.
        cursor.execute('''SELECT m.local_entity_id FROM tenant_integration_mappings m
                          JOIN employees e ON e.id=m.local_entity_id AND e.tenant_id=m.tenant_id
                          WHERE m.tenant_id=%s AND m.integration_id=%s AND m.entity_type=%s
                          AND m.external_id=%s AND m.enabled=1 FOR SHARE''',
                       (tenant_id, integration_id, kind, external))
        row = cursor.fetchone()
        return row['local_entity_id'] if row else None
    finally:
        cursor.close()
