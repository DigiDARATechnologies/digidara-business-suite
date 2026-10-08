"""Owner notification for a human handoff.

Whether a conversation needs a person is decided by the AI (the
`request_human_agent` tool, see agent_tools.py) -- there is no keyword or phrase
matching here any more. This module only emails the business owner.
"""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from email_client import EmailNotConfigured, send_email
from models import User

logger = logging.getLogger("digidara.handoff")


def notify_handoff(
    db: Session,
    *,
    tenant_id: str,
    agent_name: str,
    channel: str,
    visitor_message: str,
    reason: str | None = None,
) -> None:
    """Emails the tenant's owner that a visitor needs a person. Best effort: a
    notification failure (unconfigured SMTP, network error, etc.) must never
    break message delivery to the visitor, so this only logs.
    """
    # Team seats are out of scope for now (see PROJECT_SPEC.md) -- every
    # tenant has exactly one user, so no ordering is needed to pick "the"
    # owner.
    owner = db.scalar(select(User).where(User.tenant_id == tenant_id))
    if owner is None:
        return
    reason_line = f"Why: {reason}\n\n" if reason else ""
    try:
        send_email(
            to=owner.email,
            subject=f"{agent_name}: a visitor needs a person",
            body=(
                f"A visitor on {channel} needs a person to follow up while chatting with {agent_name}.\n\n"
                f"{reason_line}"
                f"Their latest message:\n\"{visitor_message}\"\n\n"
                "Open your Digidara dashboard's Leads tab to reply."
            ),
        )
    except EmailNotConfigured:
        logger.info("Handoff notification skipped for tenant %s: email not configured.", tenant_id)
    except Exception:
        logger.exception("Failed to send handoff notification email for tenant %s", tenant_id)
