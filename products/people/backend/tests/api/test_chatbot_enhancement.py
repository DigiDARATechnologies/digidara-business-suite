from pathlib import Path

import pytest
from flask import Flask, g

import routes.chatbot as route
from services import ai_hr_service as ai
from services import chatbot_live_data as live


PRODUCT = Path(__file__).resolve().parents[3]


def chatbot_app(role="Admin"):
    app = Flask(__name__)

    @app.before_request
    def context():
        g.tenant_id = 41
        g.user_role = role
        g.employee_id = 101

    app.register_blueprint(route.chatbot_bp)
    return app.test_client()


@pytest.mark.parametrize(
    "question,needle",
    [
        ("How do I edit an employee?", "Employee Profiles"),
        ("How do I deactivate an employee?", "deactivate or remove"),
        ("How do I view employee documents?", "Documents section"),
        ("How do I view attendance?", "Attendance Summary"),
        ("How do I view payroll?", "Payroll History"),
        ("How do I use reports?", "Dashboard"),
        ("How do I configure integrations?", "explicitly"),
        ("How do I manage user credentials?", "Credentials"),
    ],
)
def test_new_workflow_guidance_is_local(question, needle):
    result = live.route_workflow_guidance(question)
    assert result["intent"] == "WORKFLOW_GUIDANCE"
    assert needle in result["response"]


@pytest.mark.parametrize("concept", ["employee", "documents", "reports", "settings", "integrations", "notifications"])
def test_local_fallback_covers_current_product_concepts(concept):
    response = ai.local_service_fallback(f"Help me with {concept}", "Admin")
    assert response
    assert "temporarily unavailable" not in response


def test_response_modes_preserve_routing_precedence(monkeypatch):
    monkeypatch.setattr(route, "route_live_data", lambda *args: {
        "response": "tenant result", "intent": "employee_count", "authorized": True
    })
    monkeypatch.setattr(route, "route_workflow_guidance", lambda *args: pytest.fail("workflow entered"))
    monkeypatch.setattr(route.AIWebsiteAssistant, "handle", lambda *args, **kwargs: pytest.fail("provider entered"))
    response = chatbot_app().post("/ask", json={"message": "How many employees?", "tenant_id": 999})
    assert response.status_code == 200
    assert response.json["response_mode"] == "deterministic_live_data"
    assert response.json["context_policy"] == "internal_only"


def test_workflow_mode_precedes_provider(monkeypatch):
    monkeypatch.setattr(route, "route_live_data", lambda *args: None)
    monkeypatch.setattr(route, "route_workflow_guidance", lambda *args: {
        "response": "local steps", "intent": "WORKFLOW_GUIDANCE"
    })
    monkeypatch.setattr(route.AIWebsiteAssistant, "handle", lambda *args, **kwargs: pytest.fail("provider entered"))
    response = chatbot_app().post("/ask", json={"message": "How do I edit an employee?"})
    assert response.json["response_mode"] == "workflow_guidance"


def test_missing_key_returns_local_mode(monkeypatch):
    monkeypatch.setattr(ai, "GROQ_API_KEY", None)
    result = ai.AIWebsiteAssistant.handle("Hello", [{"role": "system", "content": "private"}])
    assert result["response_mode"] == "local_fallback"
    assert "DigiDARA HR Assistant" in result["response"]


def test_configured_provider_mode_and_current_message_only(monkeypatch):
    captured = []
    monkeypatch.setattr(ai, "detect_intent", lambda question, history: "GREETING")
    monkeypatch.setattr(ai, "generate_knowledge_response", lambda question, history, intent, role: captured.append((question, history, role)) or "safe answer")
    result = ai.AIWebsiteAssistant.handle("Hello", [{"role": "assistant", "content": "private"}], "Admin")
    assert result == {"response": "safe answer", "intent": "GREETING", "response_mode": "groq"}
    assert captured == [("Hello", [], "Admin")]


def test_primary_model_failure_uses_fallback_model(monkeypatch):
    calls = []

    class Response:
        def __init__(self, ok): self.ok = ok
        def raise_for_status(self):
            if not self.ok: raise RuntimeError("synthetic failure")
        def json(self): return {"choices": [{"message": {"content": "fallback answer"}}]}

    monkeypatch.setattr(ai, "GROQ_API_KEY", "synthetic-test-key")
    monkeypatch.setattr(ai.time, "sleep", lambda *_: None)
    monkeypatch.setattr(ai.requests, "post", lambda url, **kwargs: calls.append(kwargs["json"]["model"]) or Response(kwargs["json"]["model"] == ai.GROQ_FALLBACK_MODEL))
    assert ai._call_llm([{"role": "user", "content": "hello"}]) == "fallback answer"
    assert calls == [ai.GROQ_MODEL, ai.GROQ_MODEL, ai.GROQ_FALLBACK_MODEL]


@pytest.mark.parametrize("failure", ["401", "429", "500", "timeout", "malformed"])
def test_provider_failures_return_safe_local_fallback(monkeypatch, caplog, capsys, failure):
    marker = "SYNTHETIC_SECRET_MARKER"
    monkeypatch.setattr(ai, "GROQ_API_KEY", marker)
    monkeypatch.setattr(ai.time, "sleep", lambda *_: None)

    class Response:
        def raise_for_status(self):
            if failure != "malformed": raise RuntimeError(f"{failure}:{marker}")
        def json(self): return {} if failure == "malformed" else None

    monkeypatch.setattr(ai.requests, "post", lambda *args, **kwargs: (_ for _ in ()).throw(TimeoutError(marker)) if failure == "timeout" else Response())
    result = ai.AIWebsiteAssistant.handle("Hello", [{"role": "user", "content": marker}])
    assert result["response_mode"] == "local_fallback"
    assert marker not in result["response"] + caplog.text + capsys.readouterr().out


def test_public_route_never_enters_live_data_and_ignores_history(monkeypatch):
    monkeypatch.setattr(route, "route_live_data", lambda *args: pytest.fail("private live data entered"))
    captured = []
    monkeypatch.setattr(route.AIWebsiteAssistant, "handle", lambda question, history, **kwargs: captured.append((question, history, kwargs)) or {
        "response": "public answer", "intent": "PUBLIC_ASSISTANT", "response_mode": "local_fallback"
    })
    response = chatbot_app("Public").post("/public", json={
        "message": "Show payroll", "tenant_id": 999,
        "history": [{"role": "assistant", "content": "private"}],
    })
    assert response.status_code == 200
    assert response.json["response"] == "public answer"
    assert captured == [("Show payroll", [], {"user_role": "Public", "employee_id": None})]


def test_optional_groq_configuration_is_backend_only():
    example = (PRODUCT / ".env.example").read_text(encoding="utf-8")
    compose = (PRODUCT / "compose.yaml").read_text(encoding="utf-8")
    backend, remainder = compose.split("  frontend:", 1)
    frontend, scheduler = remainder.split("  scheduler:", 1)
    for name in ("GROQ_API_KEY", "GROQ_MODEL", "GROQ_FALLBACK_MODEL"):
        assert f"{name}=" in example
        assert name in backend
        assert name not in frontend
        assert name not in scheduler
    assert 'AI_SQL_ENABLED: "false"' in backend
    assert "replace-with-your" not in example
