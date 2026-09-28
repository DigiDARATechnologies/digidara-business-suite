import logging
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from email_client import EmailNotConfigured, send_email
from models import User

logger = logging.getLogger("digidara.handoff")

# Short generic words only trigger a handoff when they're the ENTIRE (trimmed)
# message -- matching them as a substring of a longer message would
# false-trigger on unrelated content ("travel agent", "my human resources
# question"). Multi-word request phrases are specific enough to safely match
# anywhere in the message instead of requiring the whole message to equal one.
EXACT_PHRASES = {"agent", "human", "representative", "support"}

REQUEST_PHRASES = [
    "talk to a human", "talk to a person", "talk to someone", "talk to an agent",
    "speak to a human", "speak to a person", "speak to someone", "speak to an agent",
    "speak with a human", "speak with a person", "speak with someone", "speak with an agent",
    "connect me to a human", "connect me to a person", "connect me to an agent",
    "connect me with a human", "connect me with a person", "connect me with an agent",
    "live agent", "real person", "human agent", "human support",
    "customer service", "customer support agent",
    "i need a human", "i need a person", "i need an agent",
]

_REQUEST_PATTERN = re.compile(r"\b(?:" + "|".join(re.escape(p) for p in REQUEST_PHRASES) + r")\b")

HANDOFF_REPLY = (
    "Thanks — I've flagged this conversation for our team to follow up personally. "
    "They'll reach out as soon as they can."
)


def requests_handoff(text: str) -> bool:
    """Whether a visitor's message is asking to talk to a human instead of
    the AI. Deliberately conservative: bare short words (EXACT_PHRASES) only
    match when they're the entire message; longer, unambiguous request
    phrases (REQUEST_PHRASES) match anywhere within it, so "Can I speak to a
    human?" matches without "I'll ask my insurance agent" false-triggering.

    Tenant-configurable handoff terms are a separate, larger follow-up (needs
    a new agent setting + dashboard UI) -- this only widens the fixed,
    built-in phrase set to cover common real phrasing.
    """
    normalized = " ".join(text.casefold().split())
    trimmed = normalized.strip(" .!?,;:")
    if trimmed in EXACT_PHRASES:
        return True
    return bool(_REQUEST_PATTERN.search(normalized))


def notify_handoff(db: Session, *, tenant_id: str, agent_name: str, channel: str, visitor_message: str) -> None:
    """Emails the tenant's owner that a visitor asked for a human. Best
    effort: a notification failure (unconfigured SMTP, network error, etc.)
    must never break message delivery to the visitor, so this only logs.
    """
    # Team seats are out of scope for now (see PROJECT_SPEC.md) -- every
    # tenant has exactly one user, so no ordering is needed to pick "the"
    # owner.
    owner = db.scalar(select(User).where(User.tenant_id == tenant_id))
    if owner is None:
        return
    try:
        send_email(
            to=owner.email,
            subject=f"{agent_name}: a visitor asked to speak with a person",
            body=(
                f"A visitor on {channel} asked to speak with a person while chatting with "
                f"{agent_name}.\n\nTheir message:\n\"{visitor_message}\"\n\n"
                "Open your Digidara dashboard's Leads tab to reply."
            ),
        )
    except EmailNotConfigured:
        logger.info("Handoff notification skipped for tenant %s: email not configured.", tenant_id)
    except Exception:
        logger.exception("Failed to send handoff notification email for tenant %s", tenant_id)
