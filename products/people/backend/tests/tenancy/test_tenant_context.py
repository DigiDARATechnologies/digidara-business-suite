import datetime
from unittest.mock import patch

import jwt
from flask import Flask, g, jsonify

from config import Config
from session_security import credential_version
from middleware.auth import register_auth_middleware


def _utcnow():
    # datetime.UTC requires Python 3.11; keep the suite runnable on 3.10+.
    return datetime.datetime.now(datetime.timezone.utc)


class Cursor:
    def __init__(self, rows): self.rows = rows
    def execute(self, _sql, _params): pass
    def fetchall(self): return self.rows
    def fetchone(self): return self.rows[0] if self.rows else None
    def close(self): pass


class Connection:
    def __init__(self, rows): self.rows = rows
    def cursor(self, dictionary=False): return Cursor(self.rows)
    def close(self): pass


def _token():
    return jwt.encode({"user_id": 7, "membership_id": 3, "session_id": "test-family", "credential_version": credential_version("test-hash"), "exp": _utcnow() + datetime.timedelta(minutes=5)}, Config.JWT_SECRET, algorithm="HS256")


def _app():
    app = Flask(__name__); app.config["TESTING"] = True
    register_auth_middleware(app)
    @app.get("/api/context")
    def context(): return jsonify({"tenant_id": g.tenant_id, "role": g.user_role})
    return app


def test_context_is_resolved_from_membership_not_tenant_header():
    rows = [{"id": 3, "tenant_id": 10, "user_id": 7, "employee_id": 11, "role": "EMPLOYEE", "status": "ACTIVE", "tenant_slug": "a", "tenant_status": "ACTIVE", "account_status": "Active", "employee_status": "Active", "password_hash": "test-hash"}]
    with patch("middleware.auth.get_db_connection", return_value=Connection(rows)):
        response = _app().test_client().get("/api/context", headers={"Authorization": f"Bearer {_token()}", "X-Tenant-ID": "999"})
    assert response.status_code == 200
    assert response.get_json()["tenant_id"] == 10


def test_missing_membership_is_rejected():
    with patch("middleware.auth.get_db_connection", return_value=Connection([])):
        response = _app().test_client().get("/api/context", headers={"Authorization": f"Bearer {_token()}"})
    assert response.status_code == 403


def test_inactive_tenant_is_rejected():
    rows = [{"id": 3, "tenant_id": 10, "user_id": 7, "employee_id": 11, "role": "EMPLOYEE", "status": "ACTIVE", "tenant_slug": "a", "tenant_status": "SUSPENDED"}]
    with patch("middleware.auth.get_db_connection", return_value=Connection(rows)):
        response = _app().test_client().get("/api/context", headers={"Authorization": f"Bearer {_token()}"})
    assert response.status_code == 403
