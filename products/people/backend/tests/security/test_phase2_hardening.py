import hashlib
import json
import logging
import sys
from pathlib import Path
from types import SimpleNamespace

import bcrypt
import jwt
import pytest
from flask import Flask, g

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from config import Config
from db_scope import TenantScopeError, scoped_execute
from runtime import RedactingLogFilter, register_error_handlers
from schemas.security_schemas import LoginRequestSchema, validate_json
from serializers.employee_serializer import can_view_financials, serialize_me_profile
from services.audit_service import compute_audit_entry_hash, record_security_anomaly, verify_audit_chain
from services.crypto_service import crypto_service
from services.export_security import sanitize_csv_cell
from services.lockout_service import clear_all_lockouts_for_tests, is_locked, record_failure, reset_failures
from services.network_security import safe_fetch
from services.password_policy import (
    hash_password,
    is_breached_password,
    is_password_reused,
    valid_password,
    verify_password,
)
import routes.auth as auth_routes
import routes.mfa as mfa_routes
import session_security as sec


def test_lockout_exponential_backoff_and_reset(monkeypatch):
    clear_all_lockouts_for_tests()
    monkeypatch.setenv("LOCKOUT_MAX_ATTEMPTS", "3")
    monkeypatch.setenv("LOCKOUT_BASE_SECONDS", "10")

    for _ in range(2):
        locked, _ = record_failure("user@example.com", "1.2.3.4")
        assert locked is False
    assert is_locked("user@example.com", "1.2.3.4")[0] is False

    locked, ttl = record_failure("user@example.com", "1.2.3.4")
    assert locked is True
    assert ttl >= 10
    assert is_locked("user@example.com", "1.2.3.4")[0] is True

    # 4th failure doubles backoff
    _, ttl2 = record_failure("user@example.com", "1.2.3.4")
    assert ttl2 >= 20

    reset_failures("user@example.com", "1.2.3.4")
    assert is_locked("user@example.com", "1.2.3.4")[0] is False


def test_password_policy_argon2id_hibp_and_history(monkeypatch):
    monkeypatch.setenv("PASSWORD_MIN_LENGTH", "12")
    monkeypatch.setenv("HIBP_CHECK_ENABLED", "true")

    assert valid_password("Short1!") is False
    assert valid_password("StrongUniquePassphrase!2026") is True

    # HIBP k-anonymity hit
    pwned_pw = "MyPwnedPassphrase!2026"
    sha1 = hashlib.sha1(pwned_pw.encode("utf-8")).hexdigest().upper()
    monkeypatch.setattr(
        "services.password_policy.requests.get",
        lambda url, timeout=2.0: SimpleNamespace(status_code=200, text=f"{sha1[5:]}:42\n"),
    )
    assert is_breached_password(pwned_pw) is True
    assert valid_password(pwned_pw) is False

    # Argon2id hash & legacy bcrypt transparent rehash
    argon_hash = hash_password("StrongUniquePassphrase!2026")
    assert argon_hash.startswith("$argon2id$")
    ok, needs_rehash = verify_password("StrongUniquePassphrase!2026", argon_hash)
    assert ok is True and needs_rehash is False

    legacy_bcrypt = bcrypt.hashpw(b"LegacyPassphrase!2026", bcrypt.gensalt()).decode("utf-8")
    ok_b, needs_rehash_b = verify_password("LegacyPassphrase!2026", legacy_bcrypt)
    assert ok_b is True and needs_rehash_b is True

    # Password history blocks reuse of last 5
    class _HistCursor:
        def execute(self, q, p=None):
            pass

        def fetchall(self):
            return [{"password_hash": argon_hash}]

    assert is_password_reused(_HistCursor(), 1, "StrongUniquePassphrase!2026") is True
    assert is_password_reused(_HistCursor(), 1, "CompletelyDifferent!2026") is False


def test_jwt_claims_kid_rotation_alg_none_and_jti_revocation(monkeypatch):
    monkeypatch.setenv("JWT_SIGNING_KEYS", json.dumps({"v1": "a" * 40, "v2": "b" * 40}))
    monkeypatch.setenv("JWT_ACTIVE_KID", "v2")
    monkeypatch.setenv("JWT_STRICT_CLAIMS", "true")

    user = {"id": 9, "password_hash": "pw-hash-value"}
    tok = sec.access_token(user, membership_id=3, family_id="fam-1")
    header = jwt.get_unverified_header(tok)
    assert header["kid"] == "v2"

    claims = sec.decode_access_token(tok)
    assert claims["iss"] == sec.jwt_issuer()
    assert claims["aud"] == sec.jwt_audience()
    assert "nbf" in claims and "jti" in claims

    # alg=none rejected
    unsigned = jwt.encode({"user_id": 9}, None, algorithm="none")
    with pytest.raises(jwt.InvalidAlgorithmError):
        sec.decode_access_token(unsigned)

    # wrong audience rejected
    wrong_aud = jwt.encode(
        {"user_id": 9, "iss": sec.jwt_issuer(), "aud": "wrong-aud"},
        "b" * 40,
        algorithm="HS256",
        headers={"kid": "v2"},
    )
    with pytest.raises(jwt.InvalidAudienceError):
        sec.decode_access_token(wrong_aud)

    # JTI revocation blocks reuse
    sec.revoke_jti(claims["jti"], ttl_seconds=60)
    with pytest.raises(jwt.InvalidTokenError):
        sec.decode_access_token(tok)


def test_csrf_origin_validation_on_cookie_refresh(monkeypatch):
    monkeypatch.setenv("CSRF_STRICT_ENABLED", "true")
    monkeypatch.setenv("CORS_ORIGINS", "https://people.bizdara.com")

    app = Flask(__name__)
    app.config["TESTING"] = True
    app.register_blueprint(auth_routes.auth_bp, url_prefix="/api")
    client = app.test_client()
    client.set_cookie("people_refresh", "x" * 64, path="/api/")

    res_bad = client.post("/api/refresh-token", headers={"Origin": "https://evil.attacker.example"})
    assert res_bad.status_code == 403
    assert res_bad.get_json()["code"] == "CSRF_FAILED"


def test_step_up_mfa_decorator(monkeypatch):
    monkeypatch.setenv("STEP_UP_MFA_REQUIRED", "true")
    app = Flask(__name__)
    app.config["TESTING"] = True

    @app.route("/api/sensitive-test", methods=["POST"])
    @mfa_routes.require_step_up_mfa
    def sensitive():
        return {"ok": True}, 200

    @app.before_request
    def set_user():
        g.user_id = 55

    client = app.test_client()
    assert client.post("/api/sensitive-test").status_code == 403

    token = mfa_routes.issue_step_up_token(55)
    assert client.post("/api/sensitive-test", headers={"X-Step-Up-Token": token}).status_code == 200


def test_tenant_scope_wrapper_and_serializers():
    app = Flask(__name__)
    with app.test_request_context("/api/employees"):
        g.tenant_id = None
        with pytest.raises(TenantScopeError):
            scoped_execute(None, "SELECT * FROM employees WHERE tenant_id=%s", (1,))

        g.tenant_id = 5
        with pytest.raises(TenantScopeError):
            scoped_execute(None, "SELECT * FROM employees WHERE id=%s", (1,))

        # HR_ADMIN cannot view financials; COMPANY_ADMIN can
        g.user_role = "HR_ADMIN"
        g.permissions = frozenset({"employee.read"})
        g.employee_id = 999
        assert can_view_financials(12) is False

        g.user_role = "COMPANY_ADMIN"
        assert can_view_financials(12) is True

    # serialize_me_profile strips *_encrypted columns
    safe = serialize_me_profile({
        "id": 1,
        "first_name": "Ada",
        "bank_account_encrypted": "v1:secret",
        "pan_encrypted": "v1:secret",
    })
    assert safe == {"id": 1, "first_name": "Ada"}


def test_schemas_error_handler_csv_ssrf_and_log_redaction(monkeypatch):
    # Global 500 error handler hides exception details
    app = Flask(__name__)
    app.config["TESTING"] = False
    app.config["PROPAGATE_EXCEPTIONS"] = False
    register_error_handlers(app)

    # Extra field rejected
    with app.app_context():
        _, err = validate_json(LoginRequestSchema, {"email": "a@b.com", "password": "pw", "is_admin": True})
        assert err is not None and err[1] == 400

    @app.route("/boom")
    def boom():
        raise RuntimeError("SELECT * FROM secret_table failed: password=123")

    res = app.test_client().get("/boom")
    assert res.status_code == 500
    body = res.get_json()
    assert "secret_table" not in json.dumps(body)
    assert "request_id" in body

    # CSV formula injection escaped
    assert sanitize_csv_cell("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("Normal Name") == "Normal Name"

    # SSRF redirect to metadata IP blocked
    monkeypatch.setattr("services.network_security.socket.getaddrinfo", lambda h, p, proto=0: [(None, None, None, None, ("93.184.216.34", p))])
    monkeypatch.setattr(
        "requests.request",
        lambda m, u, **kw: SimpleNamespace(
            is_redirect=True,
            is_permanent_redirect=False,
            headers={"Location": "http://169.254.169.254/latest/meta-data/"},
            close=lambda: None,
        ),
    )
    with pytest.raises(ValueError, match="SSRF blocked"):
        safe_fetch("https://example.com/hook")

    # Log redaction filter
    rec = logging.LogRecord("test", logging.INFO, "", 0, "auth header Bearer secret.jwt.token password=mysecret", (), None)
    RedactingLogFilter().filter(rec)
    assert "secret.jwt.token" not in rec.getMessage()
    assert "mysecret" not in rec.getMessage()


def test_envelope_dek_blind_index_audit_chain_and_anomaly(monkeypatch):
    dek = crypto_service.generate_tenant_dek()
    wrapped = crypto_service.wrap_tenant_dek(dek, tenant_id=7)
    assert crypto_service.unwrap_tenant_dek(wrapped, tenant_id=7) == dek

    idx1 = crypto_service.blind_index("ABCDE1234F", purpose="pan")
    idx2 = crypto_service.blind_index("abcde1234f", purpose="pan")
    assert idx1 == idx2 and len(idx1) == 64

    # Hash-chained audit log verification + tamper detection
    h0 = "0" * 64
    h1 = compute_audit_entry_hash(h0, 1, 10, "auth.login.success", "session", "1", "SUCCESS")
    h2 = compute_audit_entry_hash(h1, 1, 10, "payroll.export", "payroll", "9", "SUCCESS")

    class _ChainCursor:
        def __init__(self, rows):
            self._rows = rows

        def execute(self, q, p=None):
            pass

        def fetchall(self):
            return self._rows

    valid_rows = [
        {"id": 1, "tenant_id": 1, "actor_id": 10, "action": "auth.login.success", "resource_type": "session", "resource_id": "1", "result": "SUCCESS", "prev_hash": h0, "entry_hash": h1},
        {"id": 2, "tenant_id": 1, "actor_id": 10, "action": "payroll.export", "resource_type": "payroll", "resource_id": "9", "result": "SUCCESS", "prev_hash": h1, "entry_hash": h2},
    ]
    ok, count, broken = verify_audit_chain(_ChainCursor(valid_rows), tenant_id=1)
    assert ok is True and count == 2 and broken is None

    tampered_rows = [dict(valid_rows[0]), {**valid_rows[1], "action": "tampered"}]
    ok_t, _, broken_t = verify_audit_chain(_ChainCursor(tampered_rows), tenant_id=1)
    assert ok_t is False and broken_t == 2

    # Anomaly detection triggers at threshold
    alerts = []
    monkeypatch.setattr("services.audit_service.dispatch_security_alert", lambda ev, det: alerts.append((ev, det)))
    for i in range(4):
        assert record_security_anomaly("repeated_403", "user:99", threshold=4, window_seconds=60) is (i == 3)
    assert len(alerts) == 1
