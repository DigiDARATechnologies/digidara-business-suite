from authorization import require_permission
from flask import Blueprint, g, jsonify
from config import Config
from db import get_db_connection
from services.sync_service import HikCentralSync

sync_bp = Blueprint('sync', __name__)

@sync_bp.route('/hikcentral', methods=['POST'])
@require_permission("integrations.manage")
def trigger_sync():
    """N13: Reject non-owner tenants BEFORE any external I/O (PostgreSQL connection)."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id FROM tenants WHERE slug=%s AND status='ACTIVE'",
            (Config.LEGACY_INTEGRATION_OWNER_SLUG,)
        )
        owner = cursor.fetchone()
        if not owner or owner['id'] != g.tenant_id:
            return jsonify({'success': False, 'message': 'This integration is not available for your tenant'}), 403
        owner_tenant_id = owner['id']
    finally:
        cursor.close()
        conn.close()

    sync_service = HikCentralSync()
    success, result = sync_service.sync_data(owner_tenant_id=owner_tenant_id)

    if success:
        return jsonify({
            'success': True,
            'message': f'Synchronization complete. {result} records processed.',
            'count': result
        }), 200
    else:
        return jsonify({
            'success': False,
            'message': f'Synchronization failed: {result}'
        }), 500
