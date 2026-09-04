from flask import Blueprint, jsonify
from services.sync_service import HikCentralSync

sync_bp = Blueprint('sync', __name__)

@sync_bp.route('/hikcentral', methods=['POST'])
# @token_required # Commended for easy initial testing, enable for production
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
