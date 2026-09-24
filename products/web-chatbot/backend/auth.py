import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from database import get_db
from models import User
from sqlalchemy.orm import Session

bearer = HTTPBearer(auto_error=False)

ALGORITHM = "HS256"
DEFAULT_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days


def _secret() -> str:
    secret = os.environ.get("JWT_SECRET_KEY")
    if not secret:
        raise RuntimeError("JWT_SECRET_KEY must be configured.")
    return secret


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    tenant_id: str
    email: str
    role: str


def create_access_token(user: User) -> str:
    expire_minutes = int(os.environ.get("JWT_EXPIRE_MINUTES") or DEFAULT_EXPIRE_MINUTES)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.id,
        "tenant_id": user.tenant_id,
        "email": user.email,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=expire_minutes),
    }
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")

    try:
        claims = jwt.decode(credentials.credentials, _secret(), algorithms=[ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc

    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has no subject")

    # Tenant identity always comes from this authenticated DB lookup, never
    # from the token's own claims or any request input.
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer exists")

    # Revoke every session token issued before the user's last password
    # reset -- otherwise a stolen/leaked token stays valid for its full
    # 7-day life even after the password that could have been compromised
    # alongside it is changed.
    if user.password_changed_at is not None:
        issued_at = claims.get("iat")
        password_changed_at = user.password_changed_at.replace(tzinfo=timezone.utc)
        # <=, not <: iat has whole-second precision, so a token issued in the
        # same second as a password change must not survive it.
        if issued_at is None or datetime.fromtimestamp(issued_at, tz=timezone.utc) <= password_changed_at:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired, please log in again")

    return AuthenticatedUser(user_id=user.id, tenant_id=user.tenant_id, email=user.email, role=user.role)


def optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> AuthenticatedUser | None:
    """Like current_user, but returns None instead of raising when no/invalid
    token is present. Used by endpoints (like /api/chat) that serve both
    logged-in dashboard requests and unauthenticated public widget requests.
    """
    if credentials is None:
        return None
    try:
        return current_user(credentials, db)
    except HTTPException:
        return None
