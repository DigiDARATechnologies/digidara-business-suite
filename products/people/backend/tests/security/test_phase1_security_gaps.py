import hashlib
import json
import sys
import time
from pathlib import Path

import bcrypt
from flask import Flask

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import routes.auth as auth_routes
import routes.mfa as mfa_routes
from services.mfa_service import (
    RECOVERY_HASH_PREFIX,
    generate_recovery_codes,
    needs_recovery_code_migration,
    verify_and_consume_recovery_code,
)


class _FakeCursor:
    def __init__(self, user_row):
        self._user_row = user_row
        self._last = None

    def execute(self, query, params=None):
        q = " ".join(query.split())
        if "SELECT u.id FROM users u" in q:
            self._last = [{"id": self._user_row["id"]}] if self._user_row else []
        elif "SELECT u.* FROM users u" in q:
            self._last = self._user_row
        else:
            self._last = None

    def fetchall(self):
        return self._last if isinstance(self._last, list) else []

    def fetchone(self):
        return self._last if isinstance(self._last, dict) or self._last is None else None

    def close(self):
        pass


class _FakeConn:
    def __init__(self, user_row):
        self._cursor = _FakeCursor(user_row)

    def cursor(self, dictionary=False):
        return self._cursor

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


def test_login_equalizes_response_and_timing_for_unknown_wrong_and_suspended(monkeypatch):
    app = Flask(__name__)
    app.config["TESTING"] = True
    app.register_blueprint(auth_routes.auth_bp, url_prefix="/api")
    client = app.test_client()

    valid_hash = bcrypt.hashpw(b"CorrectHorseBatteryStaple!", bcrypt.gensalt()).decode("utf-8")
    suspended_user = {
        "id": 42,
        "username": "suspended",
        "email": "suspended@example.com",
        "password_hash": valid_hash,
        "account_status": "Suspended",
        "role": "Employee",
    }
    active_user = {
        "id": 43,
        "username": "active",
        "email": "active@example.com",
        "password_hash": valid_hash,
        "account_status": "Active",
        "role": "Employee",
    }

    audit_events = []
    monkeypatch.setattr(
        auth_routes,
        "write_audit",
        lambda action, resource, resource_id=None, result="SUCCESS", metadata=None: audit_events.append(
            (action, result, metadata)
        ),
    )

    # 1. Unknown user
    monkeypatch.setattr(auth_routes, "get_db_connection", lambda: _FakeConn(None))
    t0 = time.perf_counter()
    res_unknown = client.post("/api/login", json={"email": "nobody@example.com", "password": "WrongPassword123!"})
    t_unknown = time.perf_counter() - t0

    # 2. Active user, wrong password
    monkeypatch.setattr(auth_routes, "get_db_connection", lambda: _FakeConn(active_user))
    t0 = time.perf_counter()
    res_wrong = client.post("/api/login", json={"email": "active@example.com", "password": "WrongPassword123!"})
    t_wrong = time.perf_counter() - t0

    # 3. Suspended user, right password
    monkeypatch.setattr(auth_routes, "get_db_connection", lambda: _FakeConn(suspended_user))
    t0 = time.perf_counter()
    res_suspended = client.post(
        "/api/login", json={"email": "suspended@example.com", "password": "CorrectHorseBatteryStaple!"}
    )
    t_suspended = time.perf_counter() - t0

    assert res_unknown.status_code == 401
    assert res_wrong.status_code == 401
    assert res_suspended.status_code == 401
    assert res_unknown.get_json() == res_wrong.get_json() == res_suspended.get_json() == {
        "error": "Invalid credentials. Please try again."
    }

    # Unknown user must still incur bcrypt work (comparable to wrong-password bcrypt check)
    assert t_unknown >= t_wrong * 0.25
    assert t_suspended >= t_wrong * 0.25

    reasons = [meta.get("reason") for _, _, meta in audit_events]
    assert reasons == ["unknown_user", "invalid_credentials", "account_inactive"]


def test_nginx_csp_and_security_headers_complete():
    deploy_dir = BACKEND_ROOT.parent / "deploy"
    nginx_conf = (deploy_dir / "nginx.conf").read_text(encoding="utf-8")
    headers_conf = (deploy_dir / "security-headers.conf").read_text(encoding="utf-8")
    index_html = (BACKEND_ROOT.parent / "client" / "index.html").read_text(encoding="utf-8")

    assert "server_tokens off;" in nginx_conf
    assert nginx_conf.count("include /etc/nginx/snippets/security-headers.conf;") == 4

    assert "'unsafe-inline'" not in headers_conf
    assert "https://fonts.googleapis.com" in headers_conf
    assert "https://fonts.gstatic.com" in headers_conf
    assert "Permissions-Policy" in headers_conf
    assert "Cross-Origin-Opener-Policy" in headers_conf
    assert "Cross-Origin-Resource-Policy" in headers_conf
    assert "X-Frame-Options DENY" in headers_conf
    assert "<style>" not in index_html


def test_mfa_recovery_codes_hmac_single_use_and_legacy_migration():
    plain, hashed = generate_recovery_codes(8)
    assert all(h.startswith(RECOVERY_HASH_PREFIX) for h in hashed)
    assert not needs_recovery_code_migration(hashed)

    # Not a plain unsalted SHA-256 digest
    plain_sha256 = hashlib.sha256(plain[0].encode("utf-8")).hexdigest()
    assert hashed[0] != plain_sha256

    # Single-use consumption
    ok, remaining = verify_and_consume_recovery_code(plain[0], json.dumps(hashed))
    assert ok is True
    assert len(remaining) == 7

    ok_reuse, _ = verify_and_consume_recovery_code(plain[0], remaining)
    assert ok_reuse is False

    # Backward-compatible legacy SHA-256 verification + migration detection
    legacy_code = "ABCD-1234"
    legacy_hashes = [hashlib.sha256(legacy_code.encode("utf-8")).hexdigest()]
    assert needs_recovery_code_migration(legacy_hashes) is True
    ok_legacy, remaining_legacy = verify_and_consume_recovery_code(legacy_code, legacy_hashes)
    assert ok_legacy is True
    assert remaining_legacy == []


def test_mfa_login_recovery_code_audit_logged(monkeypatch):
    app = Flask(__name__)
    app.config["TESTING"] = True
    app.register_blueprint(mfa_routes.mfa_bp, url_prefix="/api")
    client = app.test_client()

    plain, hashed = generate_recovery_codes(4)
    challenge = mfa_routes.issue_mfa_challenge_token(user_id=7, membership_id=11)

    class _MfaCursor:
        def __init__(self):
            self.queries = []

        def execute(self, query, params=None):
            self.queries.append((" ".join(query.split()), params))

        def fetchone(self):
            last_q = self.queries[-1][0]
            if "FROM users WHERE id" in last_q:
                return {
                    "id": 7,
                    "username": "admin",
                    "email": "admin@example.com",
                    "account_status": "Active",
                    "password_hash": "hash",
                    "employee_id": None,
                    "mfa_backup_codes_hash": json.dumps(hashed),
                    "mfa_secret_encrypted": None,
                }
            if "FROM tenant_memberships" in last_q:
                return {"id": 11, "role": "COMPANY_ADMIN", "tenant_id": 1, "employee_id": None, "tenant_status": "ACTIVE"}
            return None

        def close(self):
            pass

    class _MfaConn:
        def cursor(self, dictionary=False):
            return _MfaCursor()

        def commit(self):
            pass

        def close(self):
            pass

    audit_events = []
    monkeypatch.setattr(mfa_routes, "get_db_connection", lambda: _MfaConn())
    monkeypatch.setattr(mfa_routes, "issue_session", lambda cursor, user, mid: {"token": "tok", "refresh_token": "ref"})
    monkeypatch.setattr(mfa_routes, "issue_crm_sso_token", lambda email, name, role: "sso")
    monkeypatch.setattr(
        mfa_routes,
        "write_audit",
        lambda action, resource, resource_id=None, result="SUCCESS", metadata=None: audit_events.append(
            (action, result, metadata)
        ),
    )

    res = client.post("/api/mfa/verify-login", json={"mfa_token": challenge, "recovery_code": plain[0]})
    assert res.status_code == 200
    assert res.get_json()["recovery_code_used"] is True
    actions = [a for a, _, _ in audit_events]
    assert "auth.mfa.recovery_code_used" in actions
    assert "auth.mfa.login_success" in actions
