from flask import Flask, g

from authorization import ROLE_PERMISSIONS
from routes import auth as auth_routes
from routes import settings as settings_routes

# user_id -> tenant_id membership, mirroring tenant_memberships rows
MEMBERSHIPS = {201: 1, 202: 2}
# username -> tenant_id, mirroring an Admin row's owning tenant
ADMINS = {"admin_a": 1, "admin_b": 2}


class CredentialsCursor:
    def __init__(self):
        self._one = None
        self.rowcount = 0

    def execute(self, sql, params=()):
        normalized = " ".join(sql.split()).lower()
        self._one = None
        self.rowcount = 0
        if "select 1 from tenant_memberships where user_id = %s and tenant_id = %s" in normalized:
            user_id, tenant_id = params
            self._one = {1: 1} if MEMBERSHIPS.get(user_id) == tenant_id else None
        elif "select employee_id from users where id = %s" in normalized:
            self._one = {"employee_id": None}
        elif normalized.startswith("update "):
            self.rowcount = 1

    def fetchone(self):
        return self._one

    def close(self):
        pass


class CredentialsConnection:
    def cursor(self, dictionary=False):
        return CredentialsCursor()

    def close(self):
        pass

    def commit(self):
        pass

    def rollback(self):
        pass


class PasswordCursor:
    def __init__(self):
        self.rowcount = 0

    def execute(self, sql, params=()):
        normalized = " ".join(sql.split()).lower()
        self.rowcount = 0
        if "update users u" in normalized and "join tenant_memberships tm" in normalized:
            _password_hash, username, tenant_id = params
            self.rowcount = 1 if ADMINS.get(username) == tenant_id else 0

    def close(self):
        pass


class PasswordConnection:
    def cursor(self, dictionary=False):
        return PasswordCursor()

    def close(self):
        pass

    def commit(self):
        pass


def make_credentials_app(monkeypatch, tenant_id=1):
    monkeypatch.setattr(auth_routes, "get_db_connection", lambda: CredentialsConnection())
    app = Flask(__name__)
    app.config["TESTING"] = True

    @app.before_request
    def as_tenant_admin():
        g.tenant_id = tenant_id
        g.user_id = 1
        g.permissions = frozenset(ROLE_PERMISSIONS["COMPANY_ADMIN"])

    app.register_blueprint(auth_routes.auth_bp, url_prefix="/api")
    return app


def make_password_app(monkeypatch, tenant_id=1, admin=True):
    monkeypatch.setattr(settings_routes, "get_db_connection", lambda: PasswordConnection())
    app = Flask(__name__)
    app.config["TESTING"] = True

    @app.before_request
    def as_tenant_user():
        g.tenant_id = tenant_id
        g.user_id = 1
        g.permissions = frozenset(ROLE_PERMISSIONS["COMPANY_ADMIN"] if admin else ROLE_PERMISSIONS["EMPLOYEE"])

    app.register_blueprint(settings_routes.settings_bp, url_prefix="/api/settings")
    return app


def test_tenant_a_admin_cannot_update_tenant_b_user_credentials(monkeypatch):
    response = make_credentials_app(monkeypatch, tenant_id=1).test_client().put(
        "/api/credentials/202", json={"status": "Suspended"}
    )
    assert response.status_code == 404


def test_tenant_a_admin_cannot_delete_tenant_b_user_credentials(monkeypatch):
    response = make_credentials_app(monkeypatch, tenant_id=1).test_client().delete("/api/credentials/202")
    assert response.status_code == 404


def test_tenant_a_admin_can_update_own_tenant_user_credentials(monkeypatch):
    response = make_credentials_app(monkeypatch, tenant_id=1).test_client().put(
        "/api/credentials/201", json={"status": "Active"}
    )
    assert response.status_code == 200


def test_admin_password_route_requires_admin_permission(monkeypatch):
    response = make_password_app(monkeypatch, tenant_id=1, admin=False).test_client().put(
        "/api/settings/password", json={"username": "admin_a", "password": "UpdatedSecret789!"}
    )
    assert response.status_code == 403


def test_admin_cannot_reset_another_tenants_admin_password(monkeypatch):
    response = make_password_app(monkeypatch, tenant_id=1, admin=True).test_client().put(
        "/api/settings/password", json={"username": "admin_b", "password": "UpdatedSecret789!"}
    )
    assert response.status_code == 404


def test_admin_can_reset_own_tenants_admin_password(monkeypatch):
    response = make_password_app(monkeypatch, tenant_id=1, admin=True).test_client().put(
        "/api/settings/password", json={"username": "admin_a", "password": "UpdatedSecret789!"}
    )
    assert response.status_code == 200
