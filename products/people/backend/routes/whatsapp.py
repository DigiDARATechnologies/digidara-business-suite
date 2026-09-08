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
    # A global verify token cannot prove tenant ownership. Activation requires a
    # documented provider contract and tenant-owned credential source.
    return jsonify({'success': False, 'code': 'WEBHOOK_VERIFICATION_UNAVAILABLE'}), 503


@whatsapp_bp.route('/webhook', methods=['POST'])
def receive_webhook():
    if request.content_type != 'application/json':
        return jsonify({'success': False, 'code': 'INVALID_CONTENT_TYPE'}), 415
    if request.content_length is not None and request.content_length > 65536:
        return jsonify({'success': False, 'code': 'PAYLOAD_TOO_LARGE'}), 413
    if request.get_json(silent=True) is None:
        return jsonify({'success': False, 'code': 'INVALID_JSON'}), 400
    # No documented signature format or tenant-owned signing secret exists.
    # Preserve raw bytes in memory only and fail before ledger/business effects.
    from services.delivery_security import verify_webhook
    from services.integration_config import IntegrationError
    try:
        verify_webhook('whatsapp_cloud',request.get_data(cache=True),
                       request.headers.get('X-Hub-Signature-256'),
                       request.headers.get('X-Webhook-Timestamp'),None)
    except IntegrationError as error:
        return jsonify({'success': False, 'code': error.code}), error.status
    return jsonify({'success': False, 'code': 'WEBHOOK_VERIFICATION_UNAVAILABLE'}), 503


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
