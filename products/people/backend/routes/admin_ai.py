"""Thin adapter: /api/admin-ai/chat.

All routing lives in services/ai_gateway_service.py (P2.4); this module only
builds request context, calls the gateway once, and maps the normalized result
onto the historical response contract. Module globals (_ai_service,
route_live_data, AdminAIChatService, has_permission) are read at request time
so tests patching them keep intercepting.
"""
import logging
from flask import Blueprint, g, jsonify, request

from authorization import has_permission, require_permission, require_admin
from services.ai.unified_ai_service import UnifiedAIService
from services.admin_ai_chat_service import AdminAIChatService
from services.chatbot_live_data import route_live_data, route_workflow_guidance
from services.ai_gateway_service import AIGatewayService

logger = logging.getLogger(__name__)

admin_ai_bp = Blueprint("admin_ai", __name__)

# Unified gateway instance (P2.2 seam preserved): tests patch this attribute.
_ai_service = UnifiedAIService()

_gateway = AIGatewayService()

# Legacy response capitalization preserved for existing clients.
_LEGACY_SOURCE_TYPES = {"policy": "Policy", "announcement": "Announcement", "document": "Document"}

# Operational miss text preserved verbatim for existing clients (requirement 9).
_OPERATIONAL_NO_DATA_ANSWER = (
    "I couldn't find matching operational data for that request. "
    "Try asking about attendance, leave requests, payroll, tasks, "
    "employee profiles, or pending approvals."
)


def _map_gateway_result(result: dict):
    """Map a normalized gateway result onto the historical admin contract.

    Returns None for knowledge misses so chat() can fall through to the legacy
    AdminAIChatService, whose verbatim response is the existing contract.
    """
    route = result.get("route")
    if route == "live_data":
        miss = result.get("response_mode") == "operational_no_data"
        return {
            "success": True,
            "answer": _OPERATIONAL_NO_DATA_ANSWER if miss else result.get("response"),
            "source_type": "live_data",
            "source_name": None if miss else result.get("intent"),
            "authorized": result.get("authorized", True),
            "confidence": 0.0 if miss else 1.0,
            "response_mode": result.get("response_mode"),
        }
    if route == "workflow_guidance":
        return {
            "success": True,
            "answer": result.get("response"),
            "source_type": result.get("source_type"),
            "source_name": result.get("intent"),
            "response_mode": result.get("response_mode"),
        }
    if route == "knowledge":
        sources = result.get("sources") or []
        top = sources[0] if sources else {}
        source_type = top.get("type") or ""
        return {
            "success": True,
            "answer": result.get("answer"),
            "source_type": _LEGACY_SOURCE_TYPES.get(source_type, source_type),
            "source_name": top.get("title") or top.get("name"),
            "confidence": result.get("confidence", 0),
            "sources": sources,
        }
    return None  # knowledge miss: legacy AdminAIChatService is the contract fallback

@admin_ai_bp.route("/chat", methods=["POST"])
@require_admin
def chat():
    try:
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            data = {}
        message = data.get("message", "")
        if not message or not isinstance(message, str):
            return jsonify({"success": False, "error": "Message is required"}), 400

        logger.info("Admin AI chat request received")
        tenant_id = getattr(g, "tenant_id", None)
        if tenant_id is not None:
            # Single gateway call: classifier -> live data / workflow / knowledge.
            result = _gateway.handle_query(
                message, tenant_id, has_permission,
                live_data_fn=route_live_data,
                workflow_fn=lambda value: route_workflow_guidance(value, audience="admin"),
                unified_fn=lambda: _ai_service,
            )
            mapped = _map_gateway_result(result)
            if mapped is not None:
                return jsonify(mapped)

        if getattr(g, "permissions", None) is not None and not has_permission("reports.read"):
            return jsonify({"success": False, "error": "Forbidden", "code": "FORBIDDEN"}), 403
        result = AdminAIChatService.handle_query(message)
        return jsonify(result)
    except Exception:
        logger.exception("Admin AI chat failed")
        return jsonify({
            "success": False,
            "error": "AI service unavailable",
            "code": "AI_SERVICE_UNAVAILABLE",
        }), 500
