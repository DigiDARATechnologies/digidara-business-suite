"""Thin adapter: /api/chatbot/ask and /api/chatbot/public.

All routing lives in services/ai_gateway_service.py (P2.4); this module only
builds request context, calls the gateway, and maps the gateway result onto
the historical response contract. Module globals (route_live_data,
route_workflow_guidance, _unified_service, has_permission, AIWebsiteAssistant)
are read at request time so tests patching them keep intercepting.
"""
import logging
from flask import Blueprint, request, jsonify, g
from services.ai_gateway_service import AIGatewayService
from services.ai.unified_ai_service import UnifiedAIService
from services.ai_website_assistant import AIWebsiteAssistant
from services.chatbot_live_data import route_live_data, route_workflow_guidance
from authorization import has_permission, require_admin

chatbot_bp = Blueprint('chatbot', __name__)
logger = logging.getLogger(__name__)

_unified_service = UnifiedAIService()
_gateway = AIGatewayService()


def _message():
    data = request.get_json(silent=True)
    value = data.get('message') if isinstance(data, dict) else None
    return value.strip() if isinstance(value, str) else ''


def _invalid_message(message):
    if not message or len(message) > 1000:
        return jsonify(success=False, error='Message must contain 1 to 1000 characters.'), 400
    return None


def _route_via_gateway(message):
    """Call the AI Gateway; module globals are resolved at call time so test
    monkeypatches on this module keep intercepting."""
    return _gateway.handle_query(
        message, g.tenant_id, has_permission,
        live_data_fn=route_live_data,
        workflow_fn=route_workflow_guidance,
        unified_fn=lambda: _unified_service,
    )


def _local_fallback(message):
    result = AIWebsiteAssistant.handle(
        question=message, history=[],
        user_role=str(getattr(g, 'user_role', 'Employee')),
        employee_id=getattr(g, 'employee_id', None),
    )
    logger.info("[AI_GATEWAY] chatbot source=local_fallback")
    return jsonify(success=True, response=result['response'],
                   intent=result.get('intent', 'UNKNOWN'), context_policy='current_message_only',
                   response_mode=result.get('response_mode', 'local_fallback'))


def _map_gateway_result(result):
    """Map the normalized gateway result onto the /api/chatbot/ask contract."""
    route = result.get("route")
    if route == "live_data" and result.get("response_mode") == "deterministic_live_data":
        return jsonify(success=True, response=result["response"], intent=result.get("intent"),
                       authorized=result.get("authorized", True),
                       context_policy='internal_only', response_mode='deterministic_live_data')
    if route == "workflow_guidance":
        return jsonify(success=True, response=result["response"], intent=result.get("intent"),
                       context_policy='internal_only', response_mode='workflow_guidance')
    if route == "knowledge":
        logger.info("[AI_GATEWAY] chatbot source=unified_gateway")
        return jsonify(success=True, response=result.get("answer"),
                       intent=result.get("intent", "KNOWLEDGE"),
                       confidence=result.get("confidence", 0),
                       sources=result.get("sources", []),
                       context_policy='tenant_scoped_knowledge',
                       response_mode='unified_rag')
    # live-data miss on operational queries and knowledge misses historically
    # fell to the message-only local assistant; behavior preserved.
    logger.info("[AI_GATEWAY] chatbot route=%s -> local_fallback", route)
    return None


@chatbot_bp.route('/ask', methods=['POST'])
@require_admin
def ask():
    message = _message()
    invalid = _invalid_message(message)
    if invalid is not None:
        return invalid
    try:
        result = _route_via_gateway(message)
        mapped = _map_gateway_result(result)
        if mapped is not None:
            return mapped
        return _local_fallback(message)
    except Exception:
        logger.warning('chatbot_request_failed scope=internal')
        return jsonify(success=False, error='Something went wrong. Please try again.'), 500


@chatbot_bp.route('/public', methods=['POST'])
def public_chat():
    message = _message()
    invalid = _invalid_message(message)
    if invalid is not None:
        return invalid
    try:
        # Forged user/assistant/safe labels cannot authorize old private output.
        result = AIWebsiteAssistant.handle(message, [], user_role='Public', employee_id=None)
        return jsonify(success=True, response=result['response'],
                       intent=result.get('intent', 'PUBLIC_ASSISTANT'), context_policy='current_message_only',
                       response_mode=result.get('response_mode', 'local_fallback'))
    except Exception:
        logger.warning('chatbot_request_failed scope=public')
        return jsonify(success=False, error='I could not prepare an answer. Please try again.'), 500


