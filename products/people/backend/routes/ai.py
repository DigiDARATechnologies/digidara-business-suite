"""Thin adapter: /api/ai/chat.

All routing lives in services/ai_gateway_service.py (P2.4); this module only
builds request context, calls the gateway once, and passes the UnifiedAIService
payload through unchanged. Module globals (_ai_service, route_live_data,
has_permission) are read at request time so tests patching them keep
intercepting.
"""
import logging
from flask import Blueprint, g, jsonify, request

from services.ai.unified_ai_service import UnifiedAIService
from services.chatbot_live_data import route_live_data, route_workflow_guidance
from authorization import has_permission, require_permission
from services.ai_gateway_service import AIGatewayService

logger = logging.getLogger(__name__)

ai_bp = Blueprint("ai", __name__)

# Singleton service instance (seam preserved: tests patch routes.ai._ai_service)
_ai_service = UnifiedAIService()

_gateway = AIGatewayService()


@ai_bp.route("/chat", methods=["POST"])
@require_permission("employee.self.read")
def chat():
    """
    Unified AI Chat endpoint.
    
    POST /api/ai/chat
    Body: {"message": "user question"}
    
    Returns:
    {
        "success": true/false,
        "answer": "grounded answer",
        "confidence": 0.0-1.0,
        "sources": [{"name": "...", "type": "...", "metadata": {...}}],
        "intent": "detected intent",
        "intent_confidence": 0.0-1.0,
        "error": "error message if any"
    }
    """
    try:
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            data = {}
        message = data.get("message", "")
        if not message or not isinstance(message, str):
            return jsonify({"success": False, "error": "Message is required"}), 400
        
        tenant_id = getattr(g, "tenant_id", None)
        if tenant_id is None:
            return jsonify({"success": False, "error": "Tenant context required"}), 400
        
        logger.info("AI chat request received tenant_id=%s", tenant_id)
        # Single gateway call: classifier -> live data / workflow / knowledge.
        result = _gateway.handle_query(
            message, tenant_id, has_permission,
            live_data_fn=route_live_data,
            workflow_fn=route_workflow_guidance,
            unified_fn=lambda: _ai_service,
        )
        route = result.get("route")
        if route == "live_data":
            if result.get("response_mode") == "deterministic_live_data":
                logger.info("[AI_GATEWAY] ai/chat source=live_data handler=%s",
                            result.get("intent"))
                return jsonify({"success": True, "answer": result.get("response"),
                                "authorized": result.get("authorized", True),
                                "response_mode": "deterministic_live_data"})
            logger.info("[AI_GATEWAY] ai/chat source=operational_no_data domain=%s",
                        result.get("intent"))
            return jsonify({"success": True,
                            "answer": ("I couldn't find matching operational data for that request. "
                                       "Try asking about attendance, leave requests, payroll, tasks, "
                                       "employee profiles, or pending approvals."),
                            "confidence": 0.0, "sources": [],
                            "response_mode": "operational_no_data"})
        if route == "workflow_guidance":
            logger.info("[AI_GATEWAY] ai/chat source=workflow_guidance")
            return jsonify({"success": True, "answer": result.get("response"),
                            "confidence": 1.0, "sources": [],
                            "intent": result.get("intent", "WORKFLOW_GUIDANCE"),
                            "response_mode": "workflow_guidance"})
        # Knowledge and knowledge-miss: raw UnifiedAIService passthrough (req 9).
        logger.info("[AI_GATEWAY] ai/chat route=%s", route)
        payload = {
            "success": result.get("success", True),
            "answer": result.get("answer"),
            "confidence": result.get("confidence", 0),
            "sources": result.get("sources", []),
        }
        if result.get("intent") is not None:
            payload["intent"] = result.get("intent")
        if result.get("intent_confidence") is not None:
            payload["intent_confidence"] = result.get("intent_confidence")
        
        if not payload.get("success") and payload.get("error"):
            return jsonify(payload), 400
        
        return jsonify(payload)
    except Exception:
        logger.exception("AI chat failed")
        return jsonify({
            "success": False,
            "error": "AI service unavailable",
            "code": "AI_SERVICE_UNAVAILABLE",
        }), 500
