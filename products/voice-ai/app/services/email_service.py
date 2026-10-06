"""Outgoing email over SMTP (used for password-reset links).

Configured from the environment, the same SMTP_* names Finance and CRM use:
SMTP_HOST, SMTP_PORT (587 = STARTTLS, 465 = SSL), SMTP_USER, SMTP_PASS,
SMTP_FROM_EMAIL (defaults to SMTP_USER) and SMTP_FROM_NAME.
"""

from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr


class EmailNotConfigured(RuntimeError):
    """SMTP settings are missing, so no email can be sent."""


def _setting(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).split("#", 1)[0].strip()


def email_configured() -> bool:
    return bool(_setting("SMTP_HOST") and _setting("SMTP_USER") and _setting("SMTP_PASS"))


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    if not email_configured():
        raise EmailNotConfigured("SMTP_HOST, SMTP_USER and SMTP_PASS must be set to send email")
    host = _setting("SMTP_HOST")
    port = int(_setting("SMTP_PORT", "587") or 587)
    user = _setting("SMTP_USER")
    sender = _setting("SMTP_FROM_EMAIL", user) or user
    name = _setting("SMTP_FROM_NAME", "DigiDara AI Voice Assistant")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((name, sender))
    message["To"] = to
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")

    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=context, timeout=20) as smtp:
            smtp.login(user, _setting("SMTP_PASS"))
            smtp.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=20) as smtp:
            smtp.starttls(context=context)
            smtp.login(user, _setting("SMTP_PASS"))
            smtp.send_message(message)
