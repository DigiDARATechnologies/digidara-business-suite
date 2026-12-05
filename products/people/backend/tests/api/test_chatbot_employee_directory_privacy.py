"""Employee-directory privacy regressions for both AI chat adapters."""
from unittest.mock import patch

import pytest
from flask import Flask, g


PROFILE_RESULT = {
    "success": True,
    "answer": (
        "Name: Qa Alpha\nEmail: qa.alpha@example.com\n"
        "Designation: Engineer\nDepartment: Engineering\nPhone: 9999999999"
    ),
    "confidence": 0.95,
    "sources": [{
        "name": "Employee Profiles",
        "type": "employee_profile",
        "title": "Qa Alpha",
        "metadata": {"email": "qa.alpha@example.com"},
    }],
    "intent": "SEARCH_EMPLOYEE",
    "intent_confidence": 0.9,
}


def _client(blueprint, prefix, permissions, role="Employee"):
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 41
        g.user_role = role
        g.employee_id = 7
        g.permissions = frozenset(permissions)

    app.register_blueprint(blueprint, url_prefix=prefix)
    return app.test_client()


@pytest.mark.parametrize(
    ("module_name", "blueprint_name", "prefix", "endpoint", "service_name", "answer_key"),
    [
        ("routes.chatbot", "chatbot_bp", "/api/chatbot", "/api/chatbot/ask", "_unified_service", "response"),
        ("routes.admin_ai", "admin_ai_bp", "/api/admin-ai", "/api/admin-ai/chat", "_ai_service", "answer"),
    ],
)
@pytest.mark.parametrize("message", ["Tell me about Qa Alpha", "show profile of admin"])
def test_employee_cannot_retrieve_colleague_contact_details(
        module_name, blueprint_name, prefix, endpoint, service_name, answer_key, message):
    module = __import__(module_name, fromlist=[blueprint_name])
    client = _client(getattr(module, blueprint_name), prefix, {"employee.self.read"})

    with patch(f"{module_name}.{service_name}") as unified:
        unified.handle_query.return_value = PROFILE_RESULT
        response = client.post(endpoint, json={"message": message})

    # The assistant is administrator-only: an employee is refused before any lookup runs,
    # so no colleague contact detail can reach the response.
    assert response.status_code == 403
    assert response.get_json()["success"] is False
    unified.handle_query.assert_not_called()
    body = response.get_data(as_text=True)
    assert "qa.alpha@example.com" not in body
    assert "9999999999" not in body


@pytest.mark.parametrize(
    ("module_name", "blueprint_name", "prefix", "endpoint", "service_name", "answer_key"),
    [
        ("routes.chatbot", "chatbot_bp", "/api/chatbot", "/api/chatbot/ask", "_unified_service", "response"),
        ("routes.admin_ai", "admin_ai_bp", "/api/admin-ai", "/api/admin-ai/chat", "_ai_service", "answer"),
    ],
)
def test_authorized_directory_reader_keeps_existing_people_search_flow(
        module_name, blueprint_name, prefix, endpoint, service_name, answer_key):
    module = __import__(module_name, fromlist=[blueprint_name])
    client = _client(getattr(module, blueprint_name), prefix, {"employee.read"}, role="Administrator")

    with patch(f"{module_name}.{service_name}") as unified:
        unified.handle_query.return_value = PROFILE_RESULT
        response = client.post(endpoint, json={"message": "Tell me about Qa Alpha"})

    assert response.status_code == 200
    data = response.get_json()
    assert "qa.alpha@example.com" in data[answer_key]
