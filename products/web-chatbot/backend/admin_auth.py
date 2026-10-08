"""Platform-admin sign-in: password + one-time code emailed over the existing Gmail SMTP.

There is exactly one admin, configured through the environment (never in code):

* ADMIN_EMAIL          the admin's login email; the OTP is mailed here
* ADMIN_PASSWORD_HASH  a PBKDF2 hash made by security.hash_password

Flow: POST /api/auth/login with those credentials -> `start_challenge` checks the
password, mails a 6-digit code and returns an opaque challenge id ->
POST /api/admin/verify-otp -> `verify_challenge` returns a short-lived admin JWT
that only `require_admin` accepts (tenant tokens can't reach /api/admin/*).

Challenge state is in-process, like rate_limit.py: fine for the single-worker
deployment; a restart just invalidates pending codes.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from auth import ALGORITHM, _secret, bearer
from email_client import send_email
from security import verify_password

logger = logging.getLogger("digidara.admin")

OTP_TTL_SECONDS = 10 * 60
OTP_MAX_ATTEMPTS = 5
ADMIN_TOKEN_MINUTES = int(os.environ.get("ADMIN_TOKEN_MINUTES") or 120)
ADMIN_TOKEN_TYPE = "admin"

# challenge_id -> [otp_hmac, expires_at (monotonic), attempts_left]
_challenges: dict[str, list] = {}
_lock = threading.Lock()


def admin_email() -> str:
    return os.environ.get("ADMIN_EMAIL", "").strip().lower()


def _password_hash() -> str:
    return os.environ.get("ADMIN_PASSWORD_HASH", "").strip()


def is_admin_email(email: str) -> bool:
    configured = admin_email()
    return bool(configured and _password_hash() and email.strip().lower() == configured)


def _otp_digest(challenge_id: str, otp: str) -> str:
    return hmac.new(_secret().encode(), f"{challenge_id}:{otp}".encode(), hashlib.sha256).hexdigest()


def mask_email(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:2]}{'*' * max(len(name) - 2, 1)}@{domain}"


def _sweep_locked(now: float) -> None:
    for key in [k for k, v in _challenges.items() if v[1] < now]:
        del _challenges[key]


def start_challenge(email: str, password: str) -> str:
    """Verify the admin password, email a fresh code, return the challenge id."""
    if not is_admin_email(email) or not verify_password(password, _password_hash()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    otp = f"{secrets.randbelow(1_000_000):06d}"
    challenge_id = secrets.token_urlsafe(24)
    now = time.monotonic()
    with _lock:
        _sweep_locked(now)
        _challenges[challenge_id] = [_otp_digest(challenge_id, otp), now + OTP_TTL_SECONDS, OTP_MAX_ATTEMPTS]

    try:
        send_email(
            to=admin_email(),
            subject="DigiDARA admin sign-in code",
            body=(
                f"Your DigiDARA admin verification code is: {otp}\n\n"
                f"It expires in {OTP_TTL_SECONDS // 60} minutes. If you did not try to sign in, "
                "change the admin password and ignore this email."
            ),
        )
    except Exception:  # noqa: BLE001 -- EmailNotConfigured or any SMTP error
        logger.exception("Could not send the admin OTP email")
        with _lock:
            _challenges.pop(challenge_id, None)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not send the verification email. Check the SMTP settings.",
        )
    return challenge_id


def verify_challenge(challenge_id: str, otp: str) -> str:
    """Check the emailed code (single use, limited attempts); return an admin JWT."""
    invalid = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired code")
    now = time.monotonic()
    with _lock:
        entry = _challenges.get(challenge_id)
        if entry is None or entry[1] < now:
            _challenges.pop(challenge_id, None)
            raise invalid
        entry[2] -= 1
        if entry[2] < 0:
            del _challenges[challenge_id]
            raise invalid
        if not hmac.compare_digest(entry[0], _otp_digest(challenge_id, otp.strip())):
            if entry[2] == 0:
                del _challenges[challenge_id]
            raise invalid
        del _challenges[challenge_id]  # single use

    issued = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": "platform-admin",
            "typ": ADMIN_TOKEN_TYPE,
            "email": admin_email(),
            "iat": issued,
            "exp": issued + timedelta(minutes=ADMIN_TOKEN_MINUTES),
        },
        _secret(),
        algorithm=ALGORITHM,
    )


def require_admin(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    """Dependency for /api/admin/*: only a token minted by `verify_challenge` passes."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    try:
        claims = jwt.decode(credentials.credentials, _secret(), algorithms=[ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc
    if claims.get("typ") != ADMIN_TOKEN_TYPE or claims.get("email") != admin_email() or not admin_email():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return claims["email"]
