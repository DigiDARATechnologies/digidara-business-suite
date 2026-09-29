import io
import pytest
from PIL import Image
from flask import Flask
from flask_limiter import Limiter
from rate_limits import client_address
from services.profile_images import normalize_image
from session_security import credential_version, session_is_current


def test_untrusted_forwarded_headers_are_ignored(monkeypatch):
    monkeypatch.setenv('TRUSTED_PROXY_CIDRS','')
    with Flask(__name__).test_request_context(headers={'X-Real-IP':'8.8.8.8','X-Forwarded-For':'9.9.9.9'},environ_base={'REMOTE_ADDR':'127.0.0.1'}):
        assert client_address()=='127.0.0.1'


def test_explicit_trusted_proxy_uses_only_overwritten_header(monkeypatch):
    monkeypatch.setenv('TRUSTED_PROXY_CIDRS','127.0.0.1/32')
    with Flask(__name__).test_request_context(headers={'X-Real-IP':'192.0.2.5','X-Forwarded-For':'9.9.9.9'},environ_base={'REMOTE_ADDR':'127.0.0.1'}):
        assert client_address()=='192.0.2.5'


def test_login_style_ip_limit_isolated_between_forwarded_clients(monkeypatch):
    monkeypatch.setenv('TRUSTED_PROXY_CIDRS','127.0.0.1/32')
    app=Flask(__name__)
    limiter=Limiter(key_func=client_address,storage_uri='memory://')
    limiter.init_app(app)

    @app.post('/login-probe')
    @limiter.limit('2 per minute')
    def login_probe():
        return {'success':True}

    client=app.test_client()
    trusted_peer={'REMOTE_ADDR':'127.0.0.1'}
    client_a={'X-Real-IP':'192.0.2.10'}
    client_b={'X-Real-IP':'198.51.100.20'}
    assert [client.post('/login-probe',headers=client_a,environ_base=trusted_peer).status_code for _ in range(3)]==[200,200,429]
    assert client.post('/login-probe',headers=client_b,environ_base=trusted_peer).status_code==200


def test_session_versions_reject_legacy_and_changed_passwords():
    assert not session_is_current({},'hash')
    assert session_is_current({'credential_version':credential_version('hash')},'hash')
    assert not session_is_current({'credential_version':credential_version('old')},'new')


@pytest.mark.parametrize('fmt,extension',[('JPEG','jpg'),('PNG','png'),('WEBP','webp')])
def test_image_reencoding_strips_appended_active_content(fmt,extension):
    stream=io.BytesIO(); Image.new('RGB',(4,4),'red').save(stream,fmt)
    content=normalize_image(io.BytesIO(stream.getvalue()+b'<script>evil()</script>'),'test.'+extension)
    assert b'<script>' not in content
    assert Image.open(io.BytesIO(content)).format=='JPEG'
