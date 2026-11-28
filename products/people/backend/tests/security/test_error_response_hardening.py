from pathlib import Path

import pytest
from flask import Flask, g

from routes import admin_ai, admin_payroll, ai, checkin, auth


SECRET = "mysql://internal-host/private_table"


class ExplodingGateway:
    def handle_query(self, *args, **kwargs):
        raise RuntimeError(SECRET)


class ExplodingCursor:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, *args, **kwargs):
        raise RuntimeError(SECRET)


class ExplodingConnection:
    def cursor(self, dictionary=False):
        return ExplodingCursor()

    def close(self):
        pass


def client_for(blueprint, prefix):
    app = Flask(__name__)
    app.config["TESTING"] = True

    @app.before_request
    def identity():
        g.tenant_id = 1
        g.user_id = 7
        g.employee_id = 101
        g.user_role = "COMPANY_ADMIN"
        g.permissions = frozenset({"*"})

    app.register_blueprint(blueprint, url_prefix=prefix)
    return app.test_client()


@pytest.mark.parametrize(
    ("module", "blueprint", "prefix"),
    [
        (ai, ai.ai_bp, "/api/ai"),
        (admin_ai, admin_ai.admin_ai_bp, "/api/admin-ai"),
    ],
)
def test_ai_500_responses_do_not_disclose_exception_text(monkeypatch, module, blueprint, prefix):
    monkeypatch.setattr(module, "_gateway", ExplodingGateway())
    response = client_for(blueprint, prefix).post(f"{prefix}/chat", json={"message": "hello"})

    assert response.status_code == 500
    assert response.get_json() == {
        "success": False,
        "error": "AI service unavailable",
        "code": "AI_SERVICE_UNAVAILABLE",
    }
    assert SECRET not in response.get_data(as_text=True)


def test_payroll_500_response_does_not_disclose_database_error(monkeypatch):
    monkeypatch.setattr(admin_payroll, "get_db_connection", lambda: ExplodingConnection())
    response = client_for(admin_payroll.admin_payroll_bp, "/api/admin/payroll").get("/api/admin/payroll")

    assert response.status_code == 500
    assert response.get_json() == {
        "success": False,
        "message": "Payroll unavailable",
        "code": "PAYROLL_UNAVAILABLE",
    }
    assert SECRET not in response.get_data(as_text=True)


def test_checkin_500_response_does_not_disclose_database_error(monkeypatch):
    monkeypatch.setattr(checkin, "can_access_employee", lambda employee_id: True)
    monkeypatch.setattr(checkin, "get_db_connection", lambda: ExplodingConnection())
    response = client_for(checkin.checkin_bp, "/api").get("/api/checkin/today/101")

    assert response.status_code == 500
    assert response.get_json() == {
        "success": False,
        "message": "Failed to fetch today's check-in status",
        "code": "CHECKIN_STATUS_UNAVAILABLE",
    }
    assert SECRET not in response.get_data(as_text=True)


def test_frontend_nginx_sends_hsts_for_every_header_scope():
    deploy_dir = Path(__file__).resolve().parents[3] / "deploy"
    config = (deploy_dir / "nginx.conf").read_text(encoding="utf-8")
    snippet = (deploy_dir / "security-headers.conf").read_text(encoding="utf-8")

    assert "server_tokens off;" in config
    assert 'add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;' in snippet
    # Server scope plus each location that declares its own add_header values;
    # nginx otherwise stops inheriting the server-level headers in that block.
    assert config.count("include /etc/nginx/snippets/security-headers.conf;") == 4


def test_login_non_string_input_returns_400_not_500():
    """Test that non-string email/password values return 400 instead of 500."""
    app = Flask(__name__)
    app.config["TESTING"] = True
    app.register_blueprint(auth.auth_bp, url_prefix="/api")

    client = app.test_client()

    # Test with array values
    response = client.post("/api/login", json={"email": ["x@y.com"], "password": ["x"]})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Email and password are required"}

    # Test with object values
    response = client.post("/api/login", json={"email": {"$ne": 1}, "password": 123})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Email and password are required"}

    # Test with number values
    response = client.post("/api/login", json={"email": 123, "password": 456})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Email and password are required"}

    # Test with null values
    response = client.post("/api/login", json={"email": None, "password": None})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Email and password are required"}
