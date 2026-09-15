"""P2.4 integration tests: one AI Gateway routes /api/chatbot/ask and
/api/admin-ai/chat. Proves: "Who is absent today?" -> Live Data, "Show leave
requests" -> Live Data, "What is probation period?" -> UnifiedAIService,
"Show announcements" -> UnifiedAIService.
"""
import logging
from unittest.mock import MagicMock, patch

from flask import Flask, g

from services.ai_gateway_service import AIGatewayService

ALLOW_ALL = lambda perm: True  # noqa: E731

UNIFIED_KNOWLEDGE = {
    "success": True,
    "answer": "The probation period is six months for all new employees.",
    "confidence": 0.9,
    "sources": [{"name": "Policies", "type": "policy", "title": "Probation Policy", "metadata": {}}],
    "intent": "SEARCH_POLICY",
    "intent_confidence": 0.8,
}
UNIFIED_ANNOUNCEMENTS = {
    "success": True,
    "answer": "Here are the latest announcements.",
    "confidence": 0.8,
    "sources": [{"name": "Announcements", "type": "announcement", "title": "Townhall", "metadata": {}}],
    "intent": "LIST_ANNOUNCEMENTS",
    "intent_confidence": 0.9,
}


def _live_db(fetchall=None):
    conn, cursor = MagicMock(), MagicMock()
    cursor.fetchone.return_value = {}
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    conn.cursor.return_value = cursor
    return patch("services.chatbot_live_data.get_db_connection", return_value=conn)


def _mock_unified(payload):
    svc = MagicMock()
    svc.handle_query.return_value = payload
    return patch("services.ai_gateway_service.get_unified_service", return_value=svc)


class TestGatewayRouting:
    def test_who_is_absent_today_is_live_data(self):
        with _live_db():
            result = AIGatewayService().handle_query("Who is absent today?", 41, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["response_mode"] == "deterministic_live_data"
        assert "absent" in result["response"].lower()
        assert result["source_type"] == "live_data"

    def test_show_leave_requests_is_live_data(self):
        with _live_db():
            result = AIGatewayService().handle_query("Show leave requests", 41, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["response_mode"] == "deterministic_live_data"

    def test_probation_period_is_unified_rag(self):
        with _mock_unified(UNIFIED_KNOWLEDGE) as unified:
            result = AIGatewayService().handle_query("What is probation period?", 41, ALLOW_ALL)
        unified().handle_query.assert_called_once()
        assert result["route"] == "knowledge"
        assert result["response_mode"] == "unified_rag"
        assert "six months" in result["answer"]
        assert result["source_type"] == "policy"

    def test_show_announcements_is_unified_rag(self):
        with _mock_unified(UNIFIED_ANNOUNCEMENTS) as unified:
            result = AIGatewayService().handle_query("Show announcements", 41, ALLOW_ALL)
        unified().handle_query.assert_called_once()
        assert result["route"] == "knowledge"
        assert result["source_type"] == "announcement"

    def test_operational_query_never_enters_unified(self):
        with _live_db(), _mock_unified(UNIFIED_KNOWLEDGE) as unified:
            AIGatewayService().handle_query("Who is absent today?", 41, ALLOW_ALL)
        unified().handle_query.assert_not_called()

    def test_knowledge_query_skips_live_data(self):
        with patch("services.chatbot_live_data.route_live_data") as live, \
                _mock_unified(UNIFIED_KNOWLEDGE):
            AIGatewayService().handle_query("What is probation period?", 41, ALLOW_ALL)
        live.assert_not_called()

    def test_trace_markers_logged(self, caplog):
        with caplog.at_level(logging.INFO):
            with _live_db():
                AIGatewayService().handle_query("Who is absent today?", 41, ALLOW_ALL)
        for marker in ("[AI_GATEWAY]", "[CLASSIFIER]", "[LIVE_DATA]"):
            assert marker in caplog.text, marker

    def test_unified_rag_marker_logged(self, caplog):
        with caplog.at_level(logging.INFO):
            with _mock_unified(UNIFIED_KNOWLEDGE):
                AIGatewayService().handle_query("What is probation period?", 41, ALLOW_ALL)
        assert "[UNIFIED_RAG]" in caplog.text

    def test_operational_no_data_when_db_fails(self):
        with patch("services.chatbot_live_data.get_db_connection", side_effect=RuntimeError("down")):
            result = AIGatewayService().handle_query("Show leave requests", 41, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["response_mode"] == "operational_no_data"
# TESTS_PART2_ANCHOR
