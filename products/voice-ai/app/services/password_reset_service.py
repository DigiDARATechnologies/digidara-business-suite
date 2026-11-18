"""Forgot password: email a one-time reset link, then set a new password.

- The link holds a random token; only its SHA-256 is stored, it expires after
  PASSWORD_RESET_TTL_MINUTES (default 30) and works once.
- Requesting a reset never reveals whether an email has an account.
- One email can belong to several workspaces (app_users is unique per tenant),
  so the email lists a link per workspace.
- A successful reset clears any lockout and records password_changed_at, which
  makes every sign-in token issued before it invalid (see api/auth.py).
"""

from __future__ import annotations

import hashlib
import html
import os
import secrets
from typing import Any

from app.services.auth_service import hash_password
from app.services.email_service import send_email

MIN_PASSWORD_LENGTH = 10


class ResetTokenInvalid(ValueError):
    """The link is unknown, already used or expired."""


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _ttl_minutes() -> int:
    try:
        value = int((os.getenv("PASSWORD_RESET_TTL_MINUTES") or "30").split("#", 1)[0].strip())
    except ValueError:
        value = 30
    return min(max(value, 5), 120)


def _app_url() -> str:
    return (os.getenv("PUBLIC_APP_URL") or "https://voiceai.digidaraaiagents.com").strip().rstrip("/")


def request_reset(db: Any, email: str) -> int:
    """Create a reset link for every active account with this email and send
    one email. Returns how many accounts were found (never shown to the caller)."""
    email = (email or "").strip().lower()
    cursor = db.cursor()
    cursor.execute(
        """SELECT u.id, u.full_name, o.name AS tenant_name, o.slug AS workspace_slug
           FROM app_users u JOIN tenants o ON o.id=u.tenant_id AND o.status='active'
           WHERE u.email=%s AND u.is_active=TRUE AND u.role_code<>'platform_admin' ORDER BY o.name""",
        (email,),
    )
    users = list(cursor.fetchall() or [])
    if not users:
        return 0
    ttl = _ttl_minutes()
    links = []
    for user in users:
        token = secrets.token_urlsafe(32)
        cursor.execute(
            """INSERT INTO password_reset_tokens (user_id, token_hash, expires_at)
               VALUES (%s, %s, DATE_ADD(UTC_TIMESTAMP(), INTERVAL %s MINUTE))""",
            (user["id"], _token_hash(token), ttl),
        )
        links.append((user, f"{_app_url()}/reset-password?token={token}"))
    db.commit()

    name = users[0].get("full_name") or "there"
    text_lines = [f"Hi {name},", "", "We received a request to reset your DigiDara AI Voice Assistant password."]
    html_items = []
    for user, link in links:
        label = f"{user['tenant_name']} (workspace: {user['workspace_slug']})"
        text_lines += ["", label, link]
        html_items.append(
            f'<p><b>{html.escape(label)}</b><br><a href="{html.escape(link)}">Reset my password</a></p>'
        )
    text_lines += ["", f"The link works once and expires in {ttl} minutes.",
                   "If you didn't ask for this, you can ignore this email; your password won't change."]
    send_email(
        email,
        "Reset your DigiDara AI password",
        "\n".join(text_lines),
        (f"<p>Hi {html.escape(name)},</p><p>We received a request to reset your DigiDara AI "
         f"Voice Assistant password.</p>{''.join(html_items)}<p>The link works once and expires "
         f"in {ttl} minutes.</p><p>If you didn't ask for this, you can ignore this email; your "
         f"password won't change.</p>"),
    )
    return len(users)


def reset_password(db: Any, token: str, new_password: str) -> dict:
    """Set a new password with a valid link. Returns the user's email and workspace."""
    if len(new_password or "") < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    cursor = db.cursor()
    cursor.execute(
        """SELECT t.id, t.user_id, u.email, o.slug AS workspace_slug
           FROM password_reset_tokens t
           JOIN app_users u ON u.id=t.user_id AND u.is_active=TRUE
           JOIN tenants o ON o.id=u.tenant_id AND o.status='active'
           WHERE t.token_hash=%s AND t.used_at IS NULL AND t.expires_at > UTC_TIMESTAMP()""",
        (_token_hash(token or ""),),
    )
    row = cursor.fetchone()
    if not row:
        raise ResetTokenInvalid("This reset link is invalid or has expired. Request a new one.")
    cursor.execute(
        """UPDATE app_users SET password_hash=%s, password_changed_at=UTC_TIMESTAMP(),
               failed_login_attempts=0, locked_until=NULL
           WHERE id=%s""",
        (hash_password(new_password), row["user_id"]),
    )
    # This link and any other open link for the same user stop working.
    cursor.execute(
        "UPDATE password_reset_tokens SET used_at=UTC_TIMESTAMP() WHERE user_id=%s AND used_at IS NULL",
        (row["user_id"],),
    )
    db.commit()
    return {"email": row["email"], "workspace_slug": row["workspace_slug"]}
