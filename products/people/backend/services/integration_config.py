"""Strict non-secret configuration. No vault, arbitrary env lookup or provider I/O."""
import json
import re

LEGACY_SOURCE = 'legacy_hikcentral_env'
PROVIDERS = {'hikcentral': {'hikcentral_postgres'}, 'whatsapp': {'whatsapp_cloud','aisensy'},
             'email': {'smtp'}}


class IntegrationError(Exception):
    def __init__(self, code='INVALID_CONFIGURATION', status=400):
        self.code, self.status = code, status
        super().__init__(code)


def object_fields(value, allowed):
    if not isinstance(value,dict) or set(value) - set(allowed):
        raise IntegrationError()
    return value


def text(value, max_length=80, identifier=False):
    pattern = r'[A-Za-z0-9_.-]+' if identifier else r"[\w .,'()-]+"
    if not isinstance(value,str) or not 1 <= len(value) <= max_length or not re.fullmatch(pattern,value):
        raise IntegrationError()
    return value


def boolean(value):
    if type(value) is not bool:
        raise IntegrationError()
    return value


def validate_config(kind, config):
    allowed = {'hikcentral':set(), 'whatsapp':{'company_name','templates'},
               'email':{'company_name','sender_name','templates'}}[kind]
    object_fields(config,allowed)
    result = {}
    for key,value in config.items():
        if key != 'templates':
            result[key] = text(value)
            continue
        object_fields(value, {'attendance_daily','leave_application'} if kind == 'whatsapp' else {'notification'})
        result[key] = {}
        for template_key, template in value.items():
            object_fields(template, {'provider_template_id','language','enabled'})
            if 'provider_template_id' not in template:
                raise IntegrationError()
            result[key][template_key] = {
                'provider_template_id': text(template['provider_template_id'],128,True),
                'language': text(template.get('language','en'),16,True),
                'enabled': boolean(template.get('enabled',False)),
            }
    return result


def public_integration(row):
    config = row['config_json']
    if isinstance(config,str):
        config = json.loads(config)
    # Allowlist serialization too: unexpected DB fields/keys never become API output.
    return {'id':row['id'], 'integration_type':row['integration_type'], 'provider':row['provider'],
            'display_name':row['display_name'], 'enabled':bool(row['enabled']), 'status':row['status'],
            'config':validate_config(row['integration_type'],config),
            'credential_source': 'legacy_environment' if row['secret_ref']==LEGACY_SOURCE else 'unbound',
            'execution_enabled':bool(row['enabled'] and row['status']=='READY' and row['secret_ref']==LEGACY_SOURCE)}


def integration(conn, tenant_id, integration_id, lock=False):
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT * FROM tenant_integrations WHERE id=%s AND tenant_id=%s' + (' FOR UPDATE' if lock else ''),
                       (integration_id,tenant_id))
        row = cursor.fetchone()
        if not row:
            raise IntegrationError('NOT_FOUND',404)
        return row
    finally:
        cursor.close()


def list_integrations(conn, tenant_id):
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT * FROM tenant_integrations WHERE tenant_id=%s ORDER BY id',(tenant_id,))
        return [public_integration(row) for row in cursor.fetchall()]
    finally:
        cursor.close()


def save_integration(conn, tenant_id, actor, payload, integration_id=None):
    allowed = {'display_name','config','enabled'}
    object_fields(payload, allowed | ({'integration_type','provider'} if integration_id is None else set()))
    cursor = conn.cursor(dictionary=True)
    try:
        if integration_id is None:
            kind, provider = payload.get('integration_type'),payload.get('provider')
            if not isinstance(kind,str) or kind not in PROVIDERS or not isinstance(provider,str) or provider not in PROVIDERS[kind]:
                raise IntegrationError()
            if payload.get('enabled',False) is not False:
                raise IntegrationError('CREATE_DISABLED_FIRST',409)
            name = text(payload.get('display_name',kind))
            config = validate_config(kind,payload.get('config',{}))
            cursor.execute("""INSERT INTO tenant_integrations
                           (tenant_id,integration_type,provider,display_name,config_json,created_by,updated_by)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)""", (tenant_id,kind,provider,name,json.dumps(config),actor,actor))
            return cursor.lastrowid
        row = integration(conn,tenant_id,integration_id,lock=True)
        kind = row['integration_type']
        name = text(payload.get('display_name',row['display_name']))
        current_config = row['config_json']
        if isinstance(current_config,str):
            current_config = json.loads(current_config)
        config = validate_config(kind,payload.get('config',current_config))
        enabled = boolean(payload.get('enabled',bool(row['enabled'])))
        if enabled and kind == 'hikcentral' and row['secret_ref'] != LEGACY_SOURCE:
            raise IntegrationError('CREDENTIAL_SOURCE_UNBOUND',409)
        if enabled and kind == 'whatsapp':
            cursor.execute('''SELECT id FROM tenant_integration_destinations
                              WHERE tenant_id=%s AND integration_id=%s AND enabled=1 LIMIT 1''', (tenant_id,integration_id))
            if not cursor.fetchone():
                raise IntegrationError('DESTINATION_REQUIRED',409)
        status = 'DISABLED' if not enabled else ('READY' if kind=='hikcentral' else 'CONFIGURED')
        cursor.execute('''UPDATE tenant_integrations SET display_name=%s,config_json=%s,enabled=%s,
                          status=%s,updated_by=%s WHERE id=%s AND tenant_id=%s''',
                       (name,json.dumps(config),enabled,status,actor,integration_id,tenant_id))
        return integration_id
    finally:
        cursor.close()


def public_destination(row):
    return {**{key:row[key] for key in ('id','integration_id','destination_type','destination_value','label')},
            'enabled':bool(row['enabled']), 'verified':bool(row['verified'])}


def list_destinations(conn, tenant_id, integration_id):
    integration(conn,tenant_id,integration_id)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT * FROM tenant_integration_destinations
                          WHERE tenant_id=%s AND integration_id=%s ORDER BY id''', (tenant_id,integration_id))
        return [public_destination(row) for row in cursor.fetchall()]
    finally:
        cursor.close()


def save_destination(conn, tenant_id, actor, integration_id, payload, destination_id=None):
    object_fields(payload, {'destination_type','destination_value','label','enabled'})
    row = integration(conn,tenant_id,integration_id,lock=True)
    if row['integration_type'] != 'whatsapp':
        raise IntegrationError('DESTINATION_NOT_SUPPORTED')
    cursor = conn.cursor(dictionary=True)
    try:
        previous = {}
        if destination_id is not None:
            cursor.execute('''SELECT * FROM tenant_integration_destinations
                              WHERE id=%s AND tenant_id=%s AND integration_id=%s FOR UPDATE''',
                           (destination_id,tenant_id,integration_id))
            previous = cursor.fetchone()
            if not previous:
                raise IntegrationError('NOT_FOUND',404)
        kind = payload.get('destination_type',previous.get('destination_type','whatsapp_phone'))
        value = payload.get('destination_value',previous.get('destination_value'))
        if kind != 'whatsapp_phone' or not isinstance(value,str) or not re.fullmatch(r'\+[1-9][0-9]{6,14}',value):
            raise IntegrationError()
        label = text(payload.get('label',previous.get('label','Notification destination')))
        enabled = boolean(payload.get('enabled',bool(previous.get('enabled',True))))
        if destination_id is None:
            cursor.execute('''INSERT INTO tenant_integration_destinations
                              (tenant_id,integration_id,destination_type,destination_value,label,enabled,created_by,updated_by)
                              VALUES (%s,%s,%s,%s,%s,%s,%s,%s)''',
                           (tenant_id,integration_id,kind,value,label,enabled,actor,actor))
            destination_id = cursor.lastrowid
        else:
            cursor.execute('''UPDATE tenant_integration_destinations SET destination_value=%s,label=%s,enabled=%s,
                              verified=%s,updated_by=%s
                              WHERE id=%s AND tenant_id=%s AND integration_id=%s''',
                           (value,label,enabled,bool(previous['verified'] and previous['destination_value']==value),actor,destination_id,tenant_id,integration_id))
        return destination_id
    finally:
        cursor.close()


def active_destinations(conn, tenant_id, integration_id):
    """No F2 delivery route consumes this. Never use a global fallback recipient."""
    integration(conn,tenant_id,integration_id)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT d.* FROM tenant_integration_destinations d
                          JOIN tenant_integrations i ON i.id=d.integration_id AND i.tenant_id=d.tenant_id
                          JOIN tenants t ON t.id=i.tenant_id
                          WHERE d.tenant_id=%s AND d.integration_id=%s AND i.enabled=1
                          AND t.status='ACTIVE' AND d.enabled=1 AND d.verified=1''', (tenant_id,integration_id))
        return [public_destination(row) for row in cursor.fetchall()]
    finally:
        cursor.close()


def legacy_hikcentral_owner(conn, tenant_id=None):
    cursor = conn.cursor(dictionary=True)
    try:
        query = """SELECT i.tenant_id AS id FROM tenant_integrations i JOIN tenants t ON t.id=i.tenant_id
                   WHERE i.integration_type='hikcentral' AND i.provider='hikcentral_postgres'
                   AND i.secret_ref=%s AND i.enabled=1 AND i.status='READY' AND t.status='ACTIVE'"""
        args = (LEGACY_SOURCE,)
        if tenant_id is not None:
            query += ' AND i.tenant_id=%s'
            args += (tenant_id,)
        cursor.execute(query + ' FOR SHARE', args)
        return cursor.fetchone()
    finally:
        cursor.close()


def bootstrap_legacy_hikcentral(conn, owner_slug):
    """Migration/operator-only DML. Never transfer, overwrite, or re-enable a row."""
    cursor = conn.cursor()
    try:
        cursor.execute("""INSERT INTO tenant_integrations
                       (tenant_id,integration_type,provider,display_name,enabled,status,config_json,secret_ref)
                       SELECT id,'hikcentral','hikcentral_postgres','Legacy HikCentral',1,'READY',JSON_OBJECT(),%s
                       FROM tenants WHERE slug=%s AND status='ACTIVE'
                       AND NOT EXISTS (SELECT 1 FROM tenant_integrations WHERE secret_ref=%s)
                       ON DUPLICATE KEY UPDATE tenant_integrations.id=tenant_integrations.id""", (LEGACY_SOURCE,owner_slug,LEGACY_SOURCE))
    finally:
        cursor.close()


def resolve_legacy_pg_config(conn, tenant_id=None):
    """Internal-only resolution after DB ownership/enable checks; never API output."""
    owner = legacy_hikcentral_owner(conn,tenant_id)
    if not owner:
        raise IntegrationError('INTEGRATION_UNAVAILABLE',403)
    from config import Config
    pg_config = {'host':Config.PG_HOST,'user':Config.PG_USER,
                         'password':Config.PG_PASSWORD,'database':Config.PG_NAME,
                         'port':Config.PG_PORT,'connect_timeout':10,
                         'options':'-c statement_timeout=60000', 'sslmode': Config.PG_SSLMODE}
    if Config.PG_SSLROOTCERT:
        pg_config['sslrootcert'] = Config.PG_SSLROOTCERT
    return owner['id'], pg_config


def whatsapp_metadata(conn, tenant_id):
    """Tenant report identity/templates only; never consult global provider defaults."""
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT name FROM tenants WHERE id=%s",(tenant_id,))
        tenant = cursor.fetchone()
        cursor.execute("SELECT config_json FROM tenant_integrations WHERE tenant_id=%s AND integration_type='whatsapp'",(tenant_id,))
        row = cursor.fetchone()
        config = row['config_json'] if row else {}
        if isinstance(config,str):
            config = json.loads(config)
        config = validate_config('whatsapp',config)
        template = config.get('templates',{}).get('attendance_daily',{})
        return {'company_name':config.get('company_name',tenant['name'] if tenant else ''),
                'template_name':template.get('provider_template_id') if template.get('enabled') else None}
    finally:
        cursor.close()
