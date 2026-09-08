from authorization import require_permission
from flask import Blueprint, jsonify, request, g

from config import Config
from db import get_db_connection
from services.integration_config import whatsapp_metadata
from services.attendance_report_service import (
    build_daily_attendance_report,
    format_daily_attendance_report,
    send_daily_attendance_report,
)

whatsapp_bp = Blueprint('whatsapp', __name__)


@whatsapp_bp.route('/webhook', methods=['GET'])
def verify_webhook():
    mode = request.args.get('hub.mode')
    token = request.args.get('hub.verify_token')
    challenge = request.args.get('hub.challenge')

    if mode == 'subscribe' and token == Config.VERIFY_TOKEN:
        return challenge or '', 200

    return jsonify({'success': False, 'message': 'Invalid verify token'}), 403


@whatsapp_bp.route('/webhook', methods=['POST'])
def receive_webhook():
    # Unverified webhook bodies are neither retained nor logged.
    return jsonify({'success': True}), 200


@whatsapp_bp.route('/attendance-report/preview', methods=['GET'])
@require_permission("reports.read")
def preview_attendance_report():
    report = build_daily_attendance_report(g.tenant_id)
    conn = get_db_connection()
    try:
        metadata = whatsapp_metadata(conn,g.tenant_id)
    finally:
        conn.close()
    return jsonify({
        'success': True,
        'template_name': metadata['template_name'],
        'recipient_configured': False,
        'data': report,
        'message': format_daily_attendance_report(report),
    }), 200


@whatsapp_bp.route('/attendance-report/send', methods=['POST'])
@require_permission("integrations.manage")
def send_attendance_report_now():
    success, result, report = send_daily_attendance_report(g.tenant_id)
    status_code = 200 if success else 400
    return jsonify({
        'success': success,
        'template_name': Config.WHATSAPP_ATTENDANCE_TEMPLATE,
        'data': report,
        'result': result,
    }), status_code
