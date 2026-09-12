"""Focused deterministic policy-intent coverage; no provider is contacted."""
from services import chatbot_live_data as live


def test_company_policy_is_terminal_and_tenant_scoped(monkeypatch):
    calls = []
    monkeypatch.setattr(live, "_query", lambda sql, params, one=False: (calls.append((sql, params)) or [{"id": 1, "title": "Leave Policy", "content": "Apply two days ahead."}]))
    result = live.route_live_data("What is our leave policy?", 81, lambda permission: permission == "policies.read")
    assert result["intent"] == "company_policy" and result["authorized"] is True
    assert "Apply two days ahead" in result["response"]
    assert calls[0][1] == (81,)


def test_missing_company_policy_does_not_fall_through(monkeypatch):
    monkeypatch.setattr(live, "_query", lambda *args, **kwargs: [])
    result = live.route_live_data("What is our WFH policy?", 81, lambda permission: True)
    assert result["intent"] == "company_policy"
    assert "No active company policies" in result["response"]


def test_general_best_practices_is_not_company_policy_intent():
    assert live.route_live_data("What are common WFH policy best practices?", 81, lambda permission: True) is None
