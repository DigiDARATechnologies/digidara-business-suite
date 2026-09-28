"""Outbound transactional email via Gmail SMTP (stdlib only, no new dependency).

Used for handoff notifications: when a visitor asks for a human, the
business owner needs to actually find out, not just see it in the dashboard
next time they happen to check.
"""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

logger = logging.getLogger("digidara.email")

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465


class EmailNotConfigured(Exception):
    pass


def _credentials() -> tuple[str, str]:
    user = os.environ.get("GMAIL_SMTP_USER", "").strip()
    app_password = os.environ.get("GMAIL_SMTP_APP_PASSWORD", "").strip()
    if not user or not app_password:
        raise EmailNotConfigured("GMAIL_SMTP_USER and GMAIL_SMTP_APP_PASSWORD must be configured.")
    return user, app_password


def send_email(*, to: str, subject: str, body: str) -> None:
    """Raises EmailNotConfigured or smtplib.SMTPException on failure --
    callers that must never let a notification break the main request
    (e.g. message delivery) should catch broadly and log instead of raising.
    """
    user, app_password = _credentials()

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to
    msg.set_content(body)

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=10) as server:
        server.login(user, app_password)
        server.send_message(msg)
