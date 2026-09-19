from authorization import require_permission
from flask import Blueprint, g, jsonify
from db import get_db_connection
from services.integration_config import IntegrationError
from services.integration_execution import execute_integration, owned_hikcentral_id
from services.audit_service import close_safely
import logging

sync_bp = Blueprint('sync', __name__)
logger = logging.getLogger(__name__)


@sync_bp.route('/hikcentral', methods=['POST'])
@require_permission('integrations.manage')
def trigger_sync():
    conn = None
    try:
        conn = get_db_connection()
        tenant_id, integration_id = owned_hikcentral_id(conn, g.tenant_id)
        summary = execute_integration(conn, tenant_id, integration_id, 'sync_attendance')
        pending_activations = summary.pop('_pending_activations', [])
        conn.commit()
        if pending_activations:
            from services.activation_delivery import deliver_pending_activations
            deliver_pending_activations(pending_activations)
        return jsonify(success=True, message='Synchronization complete.',
                       count=summary['processed'], summary=summary), 200
    except IntegrationError as error:
        return jsonify(success=False, code=error.code), error.status
    except Exception:
        logger.warning('integration_execution_unavailable')
        return jsonify(success=False, code='INTEGRATION_EXECUTION_UNAVAILABLE'), 503
    finally:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                logger.warning('integration_rollback_unavailable')
        close_safely(conn)
