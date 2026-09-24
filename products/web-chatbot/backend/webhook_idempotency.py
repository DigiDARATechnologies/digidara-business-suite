import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import ProcessedWebhookEvent

logger = logging.getLogger("digidara.webhook_idempotency")


def claim_webhook_event(db: Session, provider: str, event_id: str) -> bool:
    """Atomically claim (provider, event_id) so a Meta redelivery of the same
    event is recognized and skipped instead of reprocessed.

    Returns True the first time an event id is seen (caller should process
    it) and False on any later delivery of the same id (caller should skip
    it entirely -- no message, no AI reply, no token usage). Events without
    a provider-supplied id fail open (return True) rather than silently
    dropping messages we have no way to dedupe.
    """
    if not event_id:
        return True

    db.add(ProcessedWebhookEvent(provider=provider, event_id=event_id))
    try:
        db.flush()
        return True
    except IntegrityError:
        db.rollback()
        logger.info("Skipped duplicate %s webhook event_id=%s", provider, event_id)
        return False
