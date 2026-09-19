"""Post-commit activation delivery; persisted token remains recoverable by resend."""
import logging
import os
from db import get_db_connection
from services.mail_service import MailService

logger = logging.getLogger(__name__)


def deliver_activation(email, token, token_id):
    try:
        base = os.environ.get('ACCOUNT_ACTIVATION_URL', 'http://localhost:8080/activate-account')
        sent = bool(MailService.send_activation_email(email, f'{base}?token={token}'))
    except Exception:
        sent = False
    status = 'SENT' if sent else 'FAILED'
    conn = cursor = None
    recorded = False
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE account_activation_tokens SET delivery_status=%s WHERE id=%s', (status, token_id))
        conn.commit()
        recorded = True
    except Exception:
        logger.warning('activation_delivery_status_unavailable')
    finally:
        for resource in (cursor, conn):
            if resource is not None:
                try: resource.close()
                except Exception: logger.warning('activation_delivery_cleanup_failed')
    return {'activation_email_sent': sent, 'delivery_status': status.lower(), 'delivery_status_recorded': recorded}


def deliver_pending_activations(activations):
    """Deliver tokens only after the transaction that created them commits."""
    results = []
    for activation in activations:
        results.append(deliver_activation(
            activation['email'], activation['token'], activation['token_id']
        ))
    return results
