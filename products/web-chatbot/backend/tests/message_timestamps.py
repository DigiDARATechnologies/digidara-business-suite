"""Give rapid fixture messages deterministic order on coarse Windows clocks."""
from datetime import timedelta
from sqlalchemy import event
from models import Message, utcnow


def ordered_message_timestamps(db):
    last = None

    def before_flush(session, context, instances):
        nonlocal last
        for row in session.new:
            if not isinstance(row, Message) or row.created_at is not None:
                continue  # Preserve timestamps explicitly supplied by a test.
            timestamp = utcnow()
            if last is not None and timestamp <= last:
                timestamp = last + timedelta(microseconds=1)
            row.created_at = timestamp
            last = timestamp

    event.listen(db, "before_flush", before_flush)
