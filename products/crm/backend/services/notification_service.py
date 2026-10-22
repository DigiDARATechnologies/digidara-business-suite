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


def notify_admins(tenant_id, notification_type, title, body=None):
    """Create a private notification row for every active tenant admin."""
    admin_ids = {
        row.id
        for row in User.query.filter_by(tenant_id=tenant_id, role="admin", is_active=1).all()
    }
    return [
        add_notification(admin_id, tenant_id, notification_type, title, body)
        for admin_id in sorted(admin_ids)
    ]


def notify_all_active_users(tenant_id, notification_type, title, body=None):
    """Create a private notification for every active user in a workspace."""
    user_ids = {
        row.id
        for row in User.query.filter_by(tenant_id=tenant_id, is_active=1).all()
    }
    return [
        add_notification(user_id, tenant_id, notification_type, title, body)
        for user_id in sorted(user_ids)
    ]


def notify_user_and_admins(user_id, tenant_id, notification_type, title, body=None):
    """Create independent inbox rows for the target and every active admin.

    Separate rows keep read/unread state private to each user while ensuring
    administrators receive tenant-wide operational alerts.
    """
    notifications = notify_admins(tenant_id, notification_type, title, body)
    recipient_ids = {row.user_id for row in notifications}
    if user_id:
        target = User.query.filter_by(id=user_id, tenant_id=tenant_id, is_active=1).first()
        if target:
            recipient_ids.add(target.id)
    notifications.extend(
        add_notification(recipient_id, tenant_id, notification_type, title, body)
        for recipient_id in sorted(recipient_ids - {row.user_id for row in notifications})
    )
    return notifications


def notify_admin_activity(actor_id, tenant_id, action, entity_type=None, entity_name=None, detail=None):
    """Mirror an audited CRM action into each tenant administrator's inbox."""
    actor = User.query.filter_by(id=actor_id, tenant_id=tenant_id).first() if actor_id else None
    actor_name = actor.name if actor else "CRM system"
    readable_action = str(action or "activity").replace("_", " ").strip()
    readable_entity = str(entity_type or "activity").replace("_", " ").strip()
    title = readable_action.capitalize()
    subject = f" {readable_entity} {entity_name}" if entity_name else f" {readable_entity}"
    body = f"{actor_name} performed {readable_action} on{subject}."
    if detail:
        body = f"{body} {str(detail).strip()}"
    return notify_admins(
        tenant_id,
        f"admin_activity_{entity_type or 'system'}",
        title,
        body,
    )
