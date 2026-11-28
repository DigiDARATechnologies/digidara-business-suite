"""H1 runtime configuration, proxy, readiness and observability controls."""
import io
import inspect
import json
from pathlib import Path

import pytest

from config import Config
from runtime import TrustedProxyMiddleware, trusted_networks
from services import runtime_readiness


PRODUCT_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize('value,count',[('',0),('127.0.0.1/32',1),('10.0.0.0/8,192.168.0.0/16',2),('::1/128',1)])
def test_trusted_network_parsing(value,count): assert len(trusted_networks(value))==count


@pytest.mark.parametrize('value',['garbage','10.0.0.1/99','300.1.1.1/32'])
def test_invalid_trusted_network_rejected(value):
    with pytest.raises(ValueError): trusted_networks(value)


def invoke_proxy(peer,headers=None):
    captured={}
    def app(environ,start): captured.update(environ); start('200 OK',[]); return [b'ok']
    env={'REMOTE_ADDR':peer,'wsgi.url_scheme':'http','wsgi.input':io.BytesIO()}
    env.update(headers or {})
    list(TrustedProxyMiddleware(app,'10.0.0.0/8',1)(env,lambda *a:None))
    return captured


@pytest.mark.parametrize('peer',['127.0.0.1','192.168.1.5','203.0.113.4','bad'])
def test_untrusted_forwarded_ip_ignored(peer):
    assert invoke_proxy(peer,{'HTTP_X_REAL_IP':'198.51.100.9'})['REMOTE_ADDR']==peer


def test_trusted_proxy_exact_hop_applies_ip_and_scheme():
    result=invoke_proxy('10.1.2.3',{'HTTP_X_REAL_IP':'198.51.100.9','HTTP_X_FORWARDED_PROTO':'https'})
    assert result['REMOTE_ADDR']=='198.51.100.9' and result['wsgi.url_scheme']=='https'


def test_frontend_proxy_restores_only_the_private_host_hop():
    nginx=(PRODUCT_ROOT/'deploy'/'nginx.conf').read_text(encoding='utf-8')
    compose=(PRODUCT_ROOT/'compose.yaml').read_text(encoding='utf-8')
    assert 'set_real_ip_from 172.16.0.0/12;' in nginx
    assert 'real_ip_header X-Real-IP;' in nginx
    assert 'real_ip_recursive off;' in nginx
    assert 'proxy_set_header X-Real-IP $remote_addr;' in nginx
    assert '${FRONTEND_BIND_ADDRESS:-127.0.0.1}:${FRONTEND_PORT:-8080}:80' in compose


def test_frontend_csp_restricts_active_content_and_network_access():
    nginx=(PRODUCT_ROOT/'deploy'/'nginx.conf').read_text(encoding='utf-8')
    headers=(PRODUCT_ROOT/'deploy'/'security-headers.conf').read_text(encoding='utf-8')
    expected = "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; img-src 'self' data: blob:; font-src 'self' data: https://fonts.gstatic.com; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    assert expected in headers
    assert nginx.count('include /etc/nginx/snippets/security-headers.conf;') == 4


@pytest.mark.parametrize('ip',['bad','1.2.3.4, 5.6.7.8','',None])
def test_malformed_real_ip_does_not_replace_peer(ip):
    headers={} if ip is None else {'HTTP_X_REAL_IP':ip}
    assert invoke_proxy('10.1.2.3',headers)['REMOTE_ADDR']=='10.1.2.3'


class Cursor:
    def __init__(self,rows): self.rows=iter(rows); self.closed=False
    def execute(self,*a): pass
    def fetchone(self): return next(self.rows)
    def close(self): self.closed=True
class Conn:
    def __init__(self,rows): self.cursor_value=Cursor(rows); self.closed=False
    def cursor(self): return self.cursor_value
    def close(self): self.closed=True


def test_readiness_current_schema(monkeypatch):
    monkeypatch.setattr(runtime_readiness,'latest_version',lambda:'011')
    assert runtime_readiness.check(lambda:Conn([(1,),(1,),(1,)]))==(True,'ready')


@pytest.mark.parametrize('rows,reason',[([(1,),None],'migration_ledger_missing'),([(1,),(1,),None],'schema_outdated')])
def test_readiness_schema_failures(monkeypatch,rows,reason):
    monkeypatch.setattr(runtime_readiness,'latest_version',lambda:'011')
    assert runtime_readiness.check(lambda:Conn(rows))==(False,reason)


def test_readiness_database_failure():
    assert runtime_readiness.check(lambda:(_ for _ in ()).throw(RuntimeError('PRIVATE_SECRET')))==(False,'database_unavailable')


@pytest.mark.parametrize('environment,storage,proxies,valid',[('testing','memory://','',True),('development','memory://','',True),('production','memory://','10.0.0.0/8',False),('production','redis://redis:6379/0','10.0.0.0/8',True)])
def test_rate_limit_environment_contract(monkeypatch,environment,storage,proxies,valid):
    values=dict(ENVIRONMENT=environment,SECRET_KEY='A'*40,JWT_SECRET='B'*40,DB_HOST='db',DB_USER='u',DB_PASSWORD='C'*40,DB_NAME='db',RATELIMIT_STORAGE_URI=storage,TRUSTED_PROXY_CIDRS=proxies,TRUSTED_PROXY_HOPS=1,CORS_ORIGINS='https://example.invalid',APP_TIMEZONE='Asia/Kolkata')
    for key,value in values.items(): monkeypatch.setattr(Config,key,value)
    if valid: Config.validate()
    else:
        with pytest.raises(RuntimeError) as exc: Config.validate()
        assert 'A'*20 not in str(exc.value)


@pytest.mark.parametrize('name,value',[('SECRET_KEY','replace-with-secret-value-xxxxxxxx'),('JWT_SECRET','local-only-jwt-value-xxxxxxxxxxxx'),('DB_PASSWORD','changeme-password')])
def test_production_placeholders_rejected(monkeypatch,name,value):
    for key,item in dict(ENVIRONMENT='production',SECRET_KEY='A'*40,JWT_SECRET='B'*40,DB_HOST='db',DB_USER='u',DB_PASSWORD='C'*40,DB_NAME='db',RATELIMIT_STORAGE_URI='redis://redis',TRUSTED_PROXY_CIDRS='10.0.0.0/8',TRUSTED_PROXY_HOPS=1,CORS_ORIGINS='https://example.invalid',APP_TIMEZONE='Asia/Kolkata').items(): monkeypatch.setattr(Config,key,item)
    monkeypatch.setattr(Config,name,value)
    with pytest.raises(RuntimeError): Config.validate()


@pytest.mark.parametrize('name',['SECRET_KEY','JWT_SECRET','DB_HOST','DB_USER','DB_PASSWORD','DB_NAME'])
def test_missing_production_setting_rejected(monkeypatch,name):
    for key,item in dict(ENVIRONMENT='production',SECRET_KEY='A'*40,JWT_SECRET='B'*40,DB_HOST='db',DB_USER='u',DB_PASSWORD='C'*40,DB_NAME='db',RATELIMIT_STORAGE_URI='redis://redis',TRUSTED_PROXY_CIDRS='10.0.0.0/8',TRUSTED_PROXY_HOPS=1,CORS_ORIGINS='https://example.invalid',APP_TIMEZONE='Asia/Kolkata').items(): monkeypatch.setattr(Config,key,item)
    monkeypatch.setattr(Config,name,'')
    with pytest.raises(RuntimeError) as exc: Config.validate()
    assert name in str(exc.value)


def test_production_wildcard_cors_rejected(monkeypatch):
    for key,item in dict(ENVIRONMENT='production',SECRET_KEY='A'*40,JWT_SECRET='B'*40,DB_HOST='db',DB_USER='u',DB_PASSWORD='C'*40,DB_NAME='db',RATELIMIT_STORAGE_URI='redis://redis',TRUSTED_PROXY_CIDRS='10.0.0.0/8',TRUSTED_PROXY_HOPS=1,CORS_ORIGINS='*',APP_TIMEZONE='Asia/Kolkata').items(): monkeypatch.setattr(Config,key,item)
    with pytest.raises(RuntimeError): Config.validate()


def test_hikcentral_connection_uses_certificate_verification_by_default(monkeypatch):
    monkeypatch.setattr(Config, 'PG_SSLMODE', 'verify-full')
    monkeypatch.setattr(Config, 'PG_SSLROOTCERT', '/run/secrets/hikcentral-ca.pem')
    from services.integration_config import resolve_legacy_pg_config
    class Cursor:
        def execute(self, *_args): pass
        def fetchone(self): return {'id': 1}
        def close(self): pass
    class Connection:
        def cursor(self, **_kwargs): return Cursor()
    _tenant_id, pg_config = resolve_legacy_pg_config(Connection())
    assert pg_config['sslmode'] == 'verify-full'
    assert pg_config['sslrootcert'] == '/run/secrets/hikcentral-ca.pem'


def test_liveness_is_database_independent(monkeypatch):
    import app
    monkeypatch.setattr('db.get_db_connection',lambda:(_ for _ in ()).throw(RuntimeError()))
    client=app.app.test_client()
    assert client.get('/api/health').status_code==200
    assert client.get('/api/ready').status_code==503


def test_request_id_is_server_generated():
    import app
    response=app.app.test_client().get('/api/health',headers={'X-Request-ID':'attacker-controlled'})
    assert response.headers['X-Request-ID']!='attacker-controlled' and len(response.headers['X-Request-ID'])==32


def test_scheduler_checks_readiness_before_start():
    import scheduler
    assert 'check(get_db_connection)' in inspect.getsource(scheduler.main)


def test_backend_startup_has_single_migration_owner():
    text=(PRODUCT_ROOT / 'scripts' / 'start-backend.sh').read_text()
    assert text.index('python -m migrations.runner') < text.index('exec gunicorn')


def test_docker_contract_and_secret_exclusions():
    dockerfile=(PRODUCT_ROOT / 'backend' / 'Dockerfile').read_text()
    ignored=(PRODUCT_ROOT / '.dockerignore').read_text()
    assert 'COPY backend/' in dockerfile and 'COPY --chown=app:app scripts/' in dockerfile
    for item in ('.env','private_uploads','*.key','.git'): assert item in ignored
