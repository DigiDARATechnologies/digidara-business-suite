from datetime import datetime, timedelta
import inspect

import pytest
from flask import Flask, g, request

from routes import platform


class FakeCursor:
    def __init__(self, state, dictionary=False):
        self.state = state
        self.dictionary = dictionary
        self.current = None
        self.rowcount = 0

    def execute(self, query, params=()):
        normalized = " ".join(query.lower().split())
        self.state["queries"].append((normalized, params))
        self.current = normalized
        self.rowcount = 0
        if normalized.startswith("update tenants set status"):
            self.rowcount = 1
        elif normalized.startswith("insert into audit_events"):
            self.rowcount = 1

    def fetchone(self):
        if "select count(*) as total from tenants" in self.current:
            return {"total": 2}
        if "select id, name, slug, status from tenants" in self.current:
            return {"id": 2, "name": "Tenant B", "slug": "tenant-b", "status": "ACTIVE"}
        return None

    def fetchall(self):
        if "from tenants t" in self.current and "limit %s offset %s" in self.current:
            return [{
                "id": 2,
                "name": "Tenant B",
                "display_name": "Tenant B",
                "slug": "tenant-b",
                "status": "ACTIVE",
                "country": "India",
                "timezone": "Asia/Kolkata",
                "currency": "INR",
                "employee_count": 3,
                "active_employee_count": 2,
                "admin_email": "admin@b.test",
                "admin_name": "Admin B",
                "created_at": datetime(2026, 1, 1),
                "updated_at": datetime(2026, 1, 1),
            }]
        return []

    def close(self):
        pass


class FakeConnection:
    def __init__(self):
        self.state = {"queries": [], "commits": 0, "rollbacks": 0}

    def cursor(self, dictionary=False):
        return FakeCursor(self.state, dictionary)

    def commit(self):
        self.state["commits"] += 1

    def rollback(self):
        self.state["rollbacks"] += 1

    def close(self):
        pass


@pytest.fixture
def app():
    test_app = Flask(__name__)

    @test_app.before_request
    def identity():
        g.user_role = request.headers.get("X-Test-Role", "COMPANY_ADMIN")
        g.tenant_id = int(request.headers.get("X-Test-Tenant", "1"))
        g.user_id = 99

    test_app.register_blueprint(platform.platform_bp, url_prefix="/api/platform")
    return test_app


def test_company_admin_cannot_list_platform_organizations(app, monkeypatch):
    monkeypatch.setattr(platform, "get_db_connection", lambda: pytest.fail("database must not be accessed"))
    response = app.test_client().get("/api/platform/organizations")
    assert response.status_code == 403
    assert response.get_json()["code"] == "PLATFORM_ADMIN_REQUIRED"


@pytest.mark.parametrize("method,path", [
    ("post", "/api/platform/organizations"),
    ("delete", "/api/platform/organizations/2"),
    ("get", "/api/platform/organizations/2/employees"),
    ("post", "/api/platform/organizations/2/employees"),
    ("patch", "/api/platform/organizations/2/employees/9/status"),
    ("delete", "/api/platform/organizations/2/employees/9"),
])
def test_company_admin_cannot_mutate_platform_resources(app, monkeypatch, method, path):
    monkeypatch.setattr(platform, "get_db_connection", lambda: pytest.fail("database must not be accessed"))
    response = getattr(app.test_client(), method)(path, json={})
    assert response.status_code == 403
    assert response.get_json()["code"] == "PLATFORM_ADMIN_REQUIRED"


def test_invalid_organization_and_employee_payloads_are_rejected_before_database_access(app, monkeypatch):
    monkeypatch.setattr(platform, "get_db_connection", lambda: pytest.fail("database must not be accessed"))
    headers = {"X-Test-Role": "PLATFORM_SUPER_ADMIN"}
    organization = app.test_client().post("/api/platform/organizations", json={"name": "Acme", "admin_name": "Admin", "admin_email": "invalid"}, headers=headers)
    employee = app.test_client().post("/api/platform/organizations/2/employees", json={"first_name": "Only"}, headers=headers)
    assert organization.status_code == 400
    assert employee.status_code == 400


def test_current_platform_organization_cannot_be_deleted(app, monkeypatch):
    monkeypatch.setattr(platform, "get_db_connection", lambda: pytest.fail("database must not be accessed"))
    response = app.test_client().delete(
        "/api/platform/organizations/1",
        json={"confirm_slug": "digidara"},
        headers={"X-Test-Role": "PLATFORM_SUPER_ADMIN", "X-Test-Tenant": "1"},
    )
    assert response.status_code == 409


def test_platform_serializer_handles_mysql_time_values():
    assert platform._serialize({"shift_start": timedelta(hours=9, minutes=30)}) == {"shift_start": "09:30"}


def test_platform_admin_can_list_all_organizations_with_pagination(app, monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(platform, "get_db_connection", lambda: connection)
    response = app.test_client().get(
        "/api/platform/organizations?page=1&page_size=20&search=Tenant",
        headers={"X-Test-Role": "PLATFORM_SUPER_ADMIN"},
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["pagination"] == {"page": 1, "page_size": 20, "total": 2, "total_pages": 1}
    assert payload["data"][0]["admin_email"] == "admin@b.test"
    list_query = next(query for query, _ in connection.state["queries"] if "limit %s offset %s" in query)
    assert "t.id=%s" not in list_query


def test_platform_admin_cannot_suspend_current_session_organization(app, monkeypatch):
    monkeypatch.setattr(platform, "get_db_connection", lambda: pytest.fail("database must not be accessed"))
    response = app.test_client().patch(
        "/api/platform/organizations/1/status",
        json={"status": "SUSPENDED"},
        headers={"X-Test-Role": "PLATFORM_SUPER_ADMIN", "X-Test-Tenant": "1"},
    )
    assert response.status_code == 409
    assert response.get_json()["code"] == "CURRENT_ORGANIZATION_PROTECTED"


def test_platform_admin_can_suspend_another_organization_with_audit(app, monkeypatch):
    connection = FakeConnection()
    audit = {}
    monkeypatch.setattr(platform, "get_db_connection", lambda: connection)
    monkeypatch.setattr(platform, "write_audit", lambda *args, **kwargs: audit.update({"args": args, "kwargs": kwargs}))
    response = app.test_client().patch(
        "/api/platform/organizations/2/status",
        json={"status": "SUSPENDED"},
        headers={"X-Test-Role": "PLATFORM_SUPER_ADMIN", "X-Test-Tenant": "1"},
    )
    assert response.status_code == 200
    assert response.get_json()["data"] == {"id": 2, "status": "SUSPENDED"}
    assert connection.state["commits"] == 1
    assert audit["args"][:3] == ("platform.organization.status.update", "tenant", 2)
    assert audit["kwargs"]["connection"] is connection


def test_permanent_employee_delete_removes_google_identity_before_user():
    source = inspect.unwrap(platform.delete_organization_employee).__code__
    # Keep this lifecycle guarantee visible even if the route is refactored:
    # identity credentials must be removed before the owning user.
    constants = " ".join(value for value in source.co_consts if isinstance(value, str))
    identity_delete = constants.index("DELETE FROM user_identities")
    user_delete = constants.index("DELETE FROM users")
    assert identity_delete < user_delete


class AdministratorStatusCursor(FakeCursor):
    def fetchone(self):
        if "from employees e join tenant_memberships tm" in self.current:
            return {
                "id": 9,
                "email": "admin@tenant.test",
                "membership_id": 81,
                "user_id": 44,
                "role": "COMPANY_ADMIN",
                "status": "ACTIVE",
                "account_status": "Active",
                "tenant_status": "ACTIVE",
            }
        return super().fetchone()


class AdministratorStatusConnection(FakeConnection):
    def cursor(self, dictionary=False):
        return AdministratorStatusCursor(self.state, dictionary)


def test_platform_admin_can_suspend_company_admin_and_revoke_sessions(app, monkeypatch):
    connection = AdministratorStatusConnection()
    revoked = []
    audit = {}
    monkeypatch.setattr(platform, "get_db_connection", lambda: connection)
    monkeypatch.setattr(platform, "revoke_user_sessions", lambda cursor, user_id, reason: revoked.append((user_id, reason)))
    monkeypatch.setattr(platform, "write_audit", lambda *args, **kwargs: audit.update({"args": args, "kwargs": kwargs}))

    response = app.test_client().patch(
        "/api/platform/organizations/2/employees/9/status",
        json={"status": "SUSPENDED"},
        headers={"X-Test-Role": "PLATFORM_SUPER_ADMIN", "X-Test-Tenant": "1"},
    )

    assert response.status_code == 200
    assert response.get_json()["data"] == {"id": 9, "status": "SUSPENDED"}
    queries = [query for query, _ in connection.state["queries"]]
    assert any(query.startswith("update tenant_memberships set status") for query in queries)
    assert any(query.startswith("update users set account_status") for query in queries)
    assert any(query.startswith("update employee_credentials set account_status") for query in queries)
    assert revoked == [(44, "platform_employee_suspension")]
    assert audit["args"][:3] == ("platform.organization.employee.status.update", "tenant_membership", 81)
    assert connection.state["commits"] == 1


class OrdinaryEmployeeStatusCursor(AdministratorStatusCursor):
    def fetchone(self):
        account = super().fetchone()
        if isinstance(account, dict) and account.get("role") == "COMPANY_ADMIN":
            return {**account, "role": "EMPLOYEE", "status": "SUSPENDED", "account_status": "Suspended"}
        return account


class OrdinaryEmployeeStatusConnection(FakeConnection):
    def cursor(self, dictionary=False):
        return OrdinaryEmployeeStatusCursor(self.state, dictionary)


def test_platform_admin_can_reactivate_soft_deleted_employee(app, monkeypatch):
    connection = OrdinaryEmployeeStatusConnection()
    audit = {}
    monkeypatch.setattr(platform, "get_db_connection", lambda: connection)
    monkeypatch.setattr(platform, "write_audit", lambda *args, **kwargs: audit.update({"args": args, "kwargs": kwargs}))

    response = app.test_client().patch(
        "/api/platform/organizations/2/employees/9/status",
        json={"status": "ACTIVE"},
        headers={"X-Test-Role": "PLATFORM_SUPER_ADMIN", "X-Test-Tenant": "1"},
    )

    assert response.status_code == 200
    assert response.get_json()["data"] == {"id": 9, "status": "ACTIVE"}
    queries = [query for query, _ in connection.state["queries"]]
    assert any(query.startswith("update tenant_memberships set status") for query in queries)
    assert any(query.startswith("update users set account_status") for query in queries)
    assert any(query.startswith("update employee_credentials set account_status") for query in queries)
    assert any(query.startswith("update employees set status") for query in queries)
    assert audit["args"][:3] == ("platform.organization.employee.status.update", "tenant_membership", 81)
    assert connection.state["commits"] == 1
