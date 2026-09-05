from authorization import require_permission
from flask import Blueprint, jsonify
from services.sync_service import HikCentralSync

sync_bp = Blueprint('sync', __name__)

@sync_bp.route('/hikcentral', methods=['POST'])
@require_permission("integrations.manage")
def trigger_sync():
    sync_service = HikCentralSync()
    success, result = sync_service.sync_data()
    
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
