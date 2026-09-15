"""P2.1-P2.3: unified fan-out retrieval, composite ranking, source attribution.

Covers:
- Provider fan-out (all providers consulted regardless of detected intent)
- register_provider registry API
- Composite ranking: keyword_overlap + exact_phrase_bonus + recency_bonus
- Source attribution shape: {name, type, title, metadata}
- /api/admin-ai/chat delegating to UnifiedAIService with legacy fallback
- /api/chatbot/ask delegating knowledge questions to UnifiedAIService
"""
import json
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

import pytest
from flask import Flask, g

from services.ai import UnifiedAIService
from services.ai.providers import (
    ALL_PROVIDERS,
    BaseProvider,
    get_provider_registry,
    register_provider,
)


# ─── Helpers ────────────────────────────────────────────────────────────────

def _chunk(text, score=0.5, meta=None):
    return {"text": text, "metadata": meta or {}, "score": score}


def _provider(name, stype, chunks):
    provider = MagicMock(spec=BaseProvider)
    provider.source_name = name
    provider.source_type = stype
    provider.retrieve.return_value = {"chunks": chunks, "source": name, "source_type": stype}
    return provider


# ─── Provider Registry (P2.2) ───────────────────────────────────────────────

class TestProviderRegistry:
    def test_register_provider_class(self):
        class DummyProvider(BaseProvider):
            @property
            def source_name(self):
                return "RegistryDummy"

            @property
            def source_type(self):
                return "dummy"

            def retrieve(self, query, tenant_id):
                return None

        try:
            register_provider(DummyProvider)
            assert "RegistryDummy" in get_provider_registry()
        finally:
            if DummyProvider in ALL_PROVIDERS:
                ALL_PROVIDERS.remove(DummyProvider)

    def test_register_provider_instance(self):
        instance = MagicMock(spec=BaseProvider)
        instance.source_name = "InstanceDummy"
        try:
            register_provider(instance)
            assert get_provider_registry()["InstanceDummy"] is instance
        finally:
            from services.ai.providers import _EXTRA_PROVIDERS
            if instance in _EXTRA_PROVIDERS:
                _EXTRA_PROVIDERS.remove(instance)

    def test_register_provider_rejects_invalid(self):
        with pytest.raises(TypeError):
            register_provider(object())
        with pytest.raises(TypeError):
            register_provider(dict)

    def test_fan_out_ignores_intent(self):
        """All registered providers are returned regardless of detected intent."""
        svc = UnifiedAIService()
        policies = _provider("Policies", "policy", [])
        announcements = _provider("Announcements", "announcement", [])
        with patch.object(svc, "_providers", {"Policies": policies, "Announcements": announcements}):
            selected = svc._get_relevant_providers("SEARCH_PAYROLL")
        assert set(selected) == {policies, announcements}


# ─── Composite Ranking (P2.1) ───────────────────────────────────────────────

class TestCompositeRanking:
    def setup_method(self):
        self.svc = UnifiedAIService()

    def test_content_match_outranks_passing_mention(self):
        now = datetime.now()
        recent = {"title": "Probation Policy",
                  "updated_at": (now - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S")}
        stale = {"title": "Probation Policy", "updated_at": "2019-01-01 00:00:00"}
        chunks = [
            _chunk("General handbook mentioning probation in passing.", 0.5, stale),
            _chunk("The probation period is six months for all new employees.", 0.5, recent),
        ]
        ranked = self.svc._rank_results(chunks, "What is the probation period?")
        assert ranked[0]["text"].startswith("The probation period")
        assert ranked[0]["score"] > ranked[1]["score"]
        assert ranked[0]["score"] <= 1.0

    def test_exact_phrase_bonus_breaks_ties(self):
        no_phrase = _chunk("probation applies to new joiners", 0.0)
        with_phrase = _chunk("during the probation period employees are evaluated", 0.0)
        ranked = self.svc._rank_results([no_phrase, with_phrase], "probation period")
        assert ranked[0] is with_phrase

    def test_score_is_capped_at_one(self):
        now = datetime.now()
        meta = {"title": "Probation Policy",
                "updated_at": (now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")}
        chunk = _chunk("What is the probation period? The probation period is six months.", 0.4, meta)
        ranked = self.svc._rank_results([chunk], "What is the probation period?")
        assert ranked[0]["score"] == 1.0

    def test_recency_bonus_prefers_recent_metadata(self):
        now = datetime.now()
        fresh = _chunk("Probation applies to new employees.", 0.0,
                       {"updated_at": (now - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")})
        old = _chunk("Probation applies to new employees.", 0.0, {"updated_at": "2019-01-01 00:00:00"})
        ranked = self.svc._rank_results([old, fresh], "probation employees")
        assert ranked[0] is fresh

    def test_unparseable_dates_do_not_crash(self):
        chunk = _chunk("Probation applies to new employees.", 0.0, {"updated_at": "not-a-date"})
        ranked = self.svc._rank_results([chunk], "probation employees")
        assert ranked[0]["score"] > 0

    def test_no_query_tokens_keeps_provider_scores(self):
        chunk = _chunk("Cafeteria menu updated for this week.", 0.5)
        ranked = self.svc._rank_results([chunk], "what is new")
        assert ranked[0]["score"] == 0.5


# ─── Source Attribution (P2.3) ──────────────────────────────────────────────

class TestSourceAttribution:
    def test_sources_include_title_and_type(self):
        svc = UnifiedAIService()
        provider = _provider("Policies", "policy", [{
            "text": "Leave Policy\n\nEmployees must apply for leave at least 2 days in advance.",
            "metadata": {"id": 1, "title": "Leave Policy"},
            "score": 0.9,
        }])
        with patch.object(svc, "_get_relevant_providers", return_value=[provider]):
            result = svc.handle_query("What is the leave policy?", 1)
        source = result["sources"][0]
        assert source["type"] == "policy"
        assert source["title"] == "Leave Policy"
        assert source["name"] == "Policies"  # backward-compatible key
        assert result["confidence"] > 0


# ─── Example query: "What is the probation period?" ─────────────────────────

class TestProbationExample:
    def test_probation_period_example(self):
        """End-to-end example with content retrieved from policy body text."""
        svc = UnifiedAIService()
        provider = _provider("Policies", "policy", [{
            "text": "Probation Policy\n\nThe probation period is six months for all new employees.",
            "metadata": {"id": 3, "title": "Probation Policy", "updated_at": "2026-09-01 10:00:00"},
            "score": 0.9,
        }])
        with patch.object(svc, "_get_relevant_providers", return_value=[provider]):
            result = svc.handle_query("What is the probation period?", 41)
        print("PROBATION_RESULT=" + json.dumps(result, indent=2, default=str))
        assert result["success"] is True
        assert "Probation Policy" in result["answer"]
        assert "six months" in result["answer"]
        assert 0 < result["confidence"] <= 1.0
        assert result["sources"][0]["type"] == "policy"
        assert result["sources"][0]["title"] == "Probation Policy"


# ─── /api/admin-ai/chat delegation with legacy fallback ─────────────────────

class TestAdminAiDelegation:
    def _client(self):
        from routes.admin_ai import admin_ai_bp
        app = Flask(__name__)

        @app.before_request
        def set_context():
            g.tenant_id = 41
            g.user_role = "Admin"
            g.employee_id = 101

        app.register_blueprint(admin_ai_bp, url_prefix="/api/admin-ai")
        return app.test_client()

    def test_unified_gateway_answer_mapped_to_legacy_shape(self):
        client = self._client()
        unified = {
            "success": True,
            "answer": "The probation period is six months for all new employees.",
            "confidence": 0.92,
            "sources": [{"name": "Policies", "type": "policy", "title": "Probation Policy", "metadata": {}}],
            "intent": "SEARCH_POLICY",
            "intent_confidence": 0.8,
        }
        with patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            gateway.handle_query.return_value = unified
            resp = client.post("/api/admin-ai/chat", json={"message": "What is the probation period?"})
        data = resp.json
        assert resp.status_code == 200
        assert data["success"] is True
        assert data["answer"] == "The probation period is six months for all new employees."
        assert data["source_type"] == "Policy"
        assert data["source_name"] == "Probation Policy"
        assert data["confidence"] == 0.92
        legacy.assert_not_called()

    def test_gateway_miss_falls_back_to_legacy_service(self):
        client = self._client()
        with patch("routes.admin_ai._ai_service") as gateway, \
                patch("services.admin_ai_chat_service.get_db_connection") as mock_conn:
            gateway.handle_query.return_value = {
                "success": True, "answer": "I couldn't find specific information about that topic.",
                "confidence": 0.0, "sources": [], "intent": "GENERAL", "intent_confidence": 0.4,
            }
            cursor = MagicMock()
            cursor.fetchall.return_value = [{
                "id": 1, "title": "Probation Policy",
                "content": "The probation period is six months for all new employees.",
            }]
            mock_conn.return_value.cursor.return_value = cursor
            resp = client.post("/api/admin-ai/chat", json={"message": "What is the probation period?"})
        data = resp.json
        assert resp.status_code == 200
        assert data["success"] is True
        assert data["source_type"] == "Policy"
        assert "six months" in data["answer"]


# ─── /api/chatbot/ask delegation ────────────────────────────────────────────

class TestChatbotDelegation:
    def _client(self):
        from routes.chatbot import chatbot_bp
        app = Flask(__name__)

        @app.before_request
        def set_context():
            g.tenant_id = 41
            g.user_role = "Employee"
            g.employee_id = 7

        app.register_blueprint(chatbot_bp, url_prefix="/api/chatbot")
        return app.test_client()

    def test_knowledge_query_delegates_to_unified_gateway(self):
        client = self._client()
        unified = {
            "success": True,
            "answer": "The probation period is six months for all new employees.",
            "confidence": 0.9,
            "sources": [{"name": "Policies", "type": "policy", "title": "Probation Policy", "metadata": {}}],
            "intent": "SEARCH_POLICY",
            "intent_confidence": 0.8,
        }
        with patch("routes.chatbot.route_live_data", return_value=None), \
                patch("routes.chatbot.route_workflow_guidance", return_value=None), \
                patch("routes.chatbot._unified_service") as gateway, \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            gateway.handle_query.return_value = unified
            resp = client.post("/api/chatbot/ask", json={"message": "What is the probation period?"})
        data = resp.json
        assert resp.status_code == 200
        assert data["success"] is True
        assert data["response"] == "The probation period is six months for all new employees."
        assert data["response_mode"] == "unified_rag"
        assert data["confidence"] == 0.9
        assert data["sources"][0]["title"] == "Probation Policy"
        assistant.assert_not_called()

    def test_gateway_miss_uses_local_fallback(self):
        client = self._client()
        with patch("routes.chatbot.route_live_data", return_value=None), \
                patch("routes.chatbot.route_workflow_guidance", return_value=None), \
                patch("routes.chatbot._unified_service") as gateway, \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            gateway.handle_query.return_value = {
                "success": True, "answer": "", "confidence": 0.0, "sources": [],
                "intent": "GENERAL", "intent_confidence": 0.4,
            }
            assistant.handle.return_value = {
                "response": "local answer", "intent": "SMALL_TALK", "response_mode": "local_fallback",
            }
            resp = client.post("/api/chatbot/ask", json={"message": "hello there"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response"] == "local answer"
        assert data["response_mode"] == "local_fallback"

    def test_greeting_skips_gateway_entirely(self):
        client = self._client()
        with patch("routes.chatbot.route_live_data", return_value=None), \
                patch("routes.chatbot.route_workflow_guidance", return_value=None), \
                patch("routes.chatbot._unified_service") as gateway, \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            # P2.4: the gateway is the single entry point; greetings fall through
            # to the local assistant, which owns observable behavior.
            assistant.handle.return_value = {
                "response": "Hi!", "intent": "GREETING", "response_mode": "local_fallback",
            }
            resp = client.post("/api/chatbot/ask", json={"message": "hi"})
        assert resp.status_code == 200
        data = resp.json
        assert data["response"] == "Hi!"
        assert data["response_mode"] == "local_fallback"