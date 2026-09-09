"""Local HR results and current-message-only conversational inference."""
import logging
from flask import Blueprint, request, jsonify, g
from services.ai_website_assistant import AIWebsiteAssistant
from services.chatbot_live_data import route_live_data, route_workflow_guidance
from authorization import has_permission

chatbot_bp = Blueprint('chatbot', __name__)
logger = logging.getLogger(__name__)


def _message():
    data = request.get_json(silent=True)
    value = data.get('message') if isinstance(data, dict) else None
    return value.strip() if isinstance(value, str) else ''


def _invalid_message(message):
    if not message or len(message) > 1000:
        return jsonify(success=False, error='Message must contain 1 to 1000 characters.'), 400
    return None


@chatbot_bp.route('/ask', methods=['POST'])
def ask():
    message = _message()
    invalid = _invalid_message(message)
    if invalid is not None:
        return invalid
    try:
        live_result = route_live_data(message, g.tenant_id, has_permission)
        if live_result:
            # Server provenance describes output; it never authorizes browser history.
            return jsonify(success=True, **live_result, context_policy='internal_only',
                           response_mode='deterministic_live_data')
        workflow_result = route_workflow_guidance(message)
        if workflow_result:
            return jsonify(success=True, **workflow_result, context_policy='internal_only',
                           response_mode='workflow_guidance')
        result = AIWebsiteAssistant.handle(
            question=message, history=[],
            user_role=str(getattr(g, 'user_role', 'Employee')),
            employee_id=getattr(g, 'employee_id', None),
        )
        return jsonify(success=True, response=result['response'],
                       intent=result.get('intent', 'UNKNOWN'), context_policy='current_message_only',
                       response_mode=result.get('response_mode', 'local_fallback'))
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
