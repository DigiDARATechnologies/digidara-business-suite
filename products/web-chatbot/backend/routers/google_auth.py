"""Google sign-in and self-service signup.

Flow: /start (or /signup/start) stores a single-use transaction and redirects to
Google -> Google redirects to /callback -> the ID token is verified, the user is
found (by linked Google identity, else by verified email) or, for signup, a new
business + owner is created -> a one-time code is handed to the frontend in the
URL fragment -> the frontend POSTs it to /exchange for the normal session JWT.
The session token itself never appears in a URL.
"""
import hashlib
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import google_oidc
from auth import create_access_token
from database import get_db
from models import OAuthLoginCode, OAuthLoginTransaction, Tenant, User, UserIdentity
from rate_limit import enforce_login_limits, enforce_signup_limits
from routers.auth import AuthResponse
from security import hash_password

router = APIRouter(prefix="/api/auth/google", tags=["auth"])
logger = logging.getLogger("digidara.auth.google")

PROVIDER = "google"
TRANSACTION_TTL = timedelta(minutes=10)
LOGIN_CODE_TTL = timedelta(minutes=2)


def _now() -> datetime:
    # Stored naive-UTC, matching the other DateTime columns in this schema.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _frontend_url(path: str) -> str:
    base = os.environ.get("PUBLIC_APP_BASE_URL", "http://localhost:3000").strip().rstrip("/")
    return f"{base}{path}"


def _fail(page: str, reason: str) -> RedirectResponse:
    return RedirectResponse(f"{_frontend_url(page)}?{urlencode({'google_error': reason})}", status_code=302)


def _require_enabled(signup: bool = False) -> None:
    enabled = google_oidc.signup_enabled() if signup else google_oidc.is_enabled()
    if not enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Google sign-in is not enabled")


def _begin(db: Session, mode: str, business_name: str | None) -> RedirectResponse:
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    db.add(
        OAuthLoginTransaction(
            state_hash=_sha256(state),
            nonce=nonce,
            mode=mode,
            business_name=business_name,
            expires_at=_now() + TRANSACTION_TTL,
        )
    )
    db.commit()
    return RedirectResponse(google_oidc.authorization_url(state, nonce), status_code=302)


@router.get("/status")
def google_status() -> dict[str, bool]:
    return {"enabled": google_oidc.is_enabled(), "signup_enabled": google_oidc.signup_enabled()}


@router.get("/start")
def google_start(request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    _require_enabled()
    enforce_login_limits(request, "google")
    return _begin(db, "login", None)


@router.get("/signup/start")
def google_signup_start(
    request: Request,
    business_name: str = Query(min_length=1, max_length=255),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    _require_enabled(signup=True)
    enforce_signup_limits(request)
    name = business_name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Business name is required")
    return _begin(db, "signup", name)


def _find_user(db: Session, identity: dict) -> User | None:
    linked = db.scalar(
        select(UserIdentity).where(UserIdentity.provider == PROVIDER, UserIdentity.subject == identity["sub"])
    )
    if linked is not None:
        return db.get(User, linked.user_id)
    return db.scalar(select(User).where(User.email == identity["email"]))


def _link_identity(db: Session, user: User, identity: dict) -> None:
    linked = db.scalar(
        select(UserIdentity).where(UserIdentity.provider == PROVIDER, UserIdentity.subject == identity["sub"])
    )
    if linked is None:
        linked = UserIdentity(user_id=user.id, provider=PROVIDER, subject=identity["sub"], email=identity["email"])
        db.add(linked)
    linked.email = identity["email"]
    linked.last_login_at = _now()


def _create_business(db: Session, business_name: str, email: str) -> User:
    tenant = Tenant(name=business_name, plan="free")  # model default starts the 14-day trial
    db.add(tenant)
    db.flush()
    # Google-only owners get an unusable random password; "Forgot password"
    # can set a real one later if they ever want email/password login.
    user = User(tenant_id=tenant.id, email=email, role="owner", password_hash=hash_password(secrets.token_urlsafe(48)))
    db.add(user)
    db.flush()
    return user


@router.get("/callback")
def google_callback(
    state: str | None = None,
    code: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    if not google_oidc.is_enabled():
        return _fail("/login", "disabled")
    if not state:
        return _fail("/login", "invalid_request")

    transaction = db.scalar(select(OAuthLoginTransaction).where(OAuthLoginTransaction.state_hash == _sha256(state)))
    if transaction is None or transaction.used_at is not None or transaction.expires_at < _now():
        return _fail("/login", "expired")
    transaction.used_at = _now()
    db.commit()

    fail_page = "/signup" if transaction.mode == "signup" else "/login"
    if error or not code:
        return _fail(fail_page, "cancelled")

    try:
        identity = google_oidc.verify_id_token(google_oidc.exchange_code(code), transaction.nonce)
    except google_oidc.GoogleAuthError as exc:
        logger.warning("Google sign-in rejected: %s", exc)
        return _fail(fail_page, "verification_failed")

    user = _find_user(db, identity)
    if user is None:
        if transaction.mode != "signup" or not google_oidc.signup_enabled():
            return _fail("/login", "no_account")
        user = _create_business(db, transaction.business_name or f"{identity['name'] or identity['email']}'s business", identity["email"])
        logger.info("Google signup created tenant_id=%s", user.tenant_id)

    _link_identity(db, user, identity)
    raw_code = secrets.token_urlsafe(32)
    db.add(OAuthLoginCode(code_hash=_sha256(raw_code), user_id=user.id, expires_at=_now() + LOGIN_CODE_TTL))
    db.commit()
    # Fragment, not query: it is never sent to a server or written to access logs.
    return RedirectResponse(f"{_frontend_url('/auth/google/complete')}#code={raw_code}", status_code=302)


class ExchangeRequest(BaseModel):
    code: str = Field(min_length=10, max_length=128)


@router.post("/exchange", response_model=AuthResponse)
def google_exchange(body: ExchangeRequest, db: Session = Depends(get_db)) -> AuthResponse:
    record = db.scalar(select(OAuthLoginCode).where(OAuthLoginCode.code_hash == _sha256(body.code)))
    if record is None or record.used_at is not None or record.expires_at < _now():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign-in link expired. Please try again.")
    record.used_at = _now()
    user = db.get(User, record.user_id)
    db.commit()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign-in link expired. Please try again.")
    token = create_access_token(user)
    return AuthResponse(access_token=token, email=user.email, role=user.role, tenant_id=user.tenant_id)
