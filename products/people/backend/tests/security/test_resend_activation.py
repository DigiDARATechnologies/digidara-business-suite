import hashlib
from urllib.parse import parse_qs, urlparse

from flask import g

from authorization import ROLE_PERMISSIONS
from routes import auth
from services.mail_service import MailService


class FakeCursor:
    def __init__(self, user):
        self.user = user
        self.statements = []

    def execute(self, query, params=()):
        self.statements.append((" ".join(query.split()), params))

    def fetchone(self):
        return self.user

    def close(self):
        pass


class FakeConnection:
    def __init__(self, user):
        self.cursor_instance = FakeCursor(user)
        self.committed = False
        self.rolled_back = False

    def cursor(self, dictionary=False):
        return self.cursor_instance

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


def _admin_context(app):
    context = app.test_request_context("/api/credentials/17/resend-activation", method="POST")
    context.push()
    g.permissions = frozenset(ROLE_PERMISSIONS["COMPANY_ADMIN"])
    g.tenant_id = 9
    return context


def test_resend_activation_rotates_token_and_emails_link(context_app, monkeypatch):
    connection = FakeConnection({
        "id": 17,
        "email": "tamil@example.com",
        "account_status": "Suspended",
        "membership_status": "ACTIVATION_REQUIRED",
    })
    sent = {}
    monkeypatch.setattr(auth, "get_db_connection", lambda: connection)
    monkeypatch.setattr(auth, "write_audit", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        MailService,
        "send_activation_email",
        lambda email, url: sent.update(email=email, url=url) or True,
    )
    monkeypatch.setenv("ACCOUNT_ACTIVATION_URL", "https://people.example.com/activate-account")

    context = _admin_context(context_app)
    try:
        response, status = auth.resend_activation(17)
    finally:
        context.pop()

    assert status == 200
    assert response.get_json()["success"] is True
    assert sent["email"] == "tamil@example.com"
    link = sent["url"]
    token = parse_qs(urlparse(link).query)["token"][0]
    insert_params = connection.cursor_instance.statements[2][1]
    assert insert_params == (17, hashlib.sha256(token.encode()).hexdigest())
    assert connection.committed is True
    assert connection.rolled_back is False


def test_resend_activation_is_tenant_scoped(context_app, monkeypatch):
    connection = FakeConnection(None)
    monkeypatch.setattr(auth, "get_db_connection", lambda: connection)

    context = _admin_context(context_app)
    try:
        response, status = auth.resend_activation(17)
    finally:
        context.pop()

    assert status == 404
    assert response.get_json()["message"] == "Employee account not found"
    assert len(connection.cursor_instance.statements) == 1


def test_resend_activation_rolls_back_when_email_fails(context_app, monkeypatch):
    connection = FakeConnection({
        "id": 17,
        "email": "tamil@example.com",
        "account_status": "Suspended",
        "membership_status": "ACTIVATION_REQUIRED",
    })
    monkeypatch.setattr(auth, "get_db_connection", lambda: connection)
    monkeypatch.setattr(MailService, "send_activation_email", lambda *args, **kwargs: False)

    context = _admin_context(context_app)
    try:
        response, status = auth.resend_activation(17)
    finally:
        context.pop()

    assert status == 503
    assert response.get_json()["success"] is False
    assert connection.committed is False
    assert connection.rolled_back is True


def test_employee_cannot_resend_activation(context_app, monkeypatch):
    monkeypatch.setattr(
        auth,
        "get_db_connection",
        lambda: (_ for _ in ()).throw(AssertionError("database must not be accessed")),
    )
    with context_app.test_request_context("/api/credentials/17/resend-activation", method="POST"):
        g.permissions = frozenset(ROLE_PERMISSIONS["EMPLOYEE"])
        response, status = auth.resend_activation(17)

    assert status == 403
    assert response.get_json()["code"] == "FORBIDDEN"
