from extensions import db
from models import Notification, User


def add_notification(user_id, tenant_id, notification_type, title, body=None):
    notification = Notification(
        user_id=user_id,
        tenant_id=tenant_id,
        type=notification_type,
        title=title,
        body=body,
    )
    db.session.add(notification)
    return notification


def notify_user_and_admins(user_id, tenant_id, notification_type, title, body=None):
    """Create independent inbox rows for the target and every active admin.

    Separate rows keep read/unread state private to each user while ensuring
    administrators receive tenant-wide operational alerts.
    """
    recipient_ids = {
        row.id
        for row in User.query.filter_by(tenant_id=tenant_id, role="admin", is_active=1).all()
    }
    if user_id:
        target = User.query.filter_by(id=user_id, tenant_id=tenant_id, is_active=1).first()
        if target:
            recipient_ids.add(target.id)
    return [
        add_notification(recipient_id, tenant_id, notification_type, title, body)
        for recipient_id in sorted(recipient_ids)
    ]
