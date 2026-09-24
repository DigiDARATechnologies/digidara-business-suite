import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, create_access_token, current_user
from database import get_db
from models import PasswordResetToken, Tenant, User
from rate_limit import enforce_forgot_password_limits, enforce_login_limits, enforce_reset_password_limits, enforce_signup_limits
from schemas import TenantOut
from security import hash_password, hash_reset_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger("digidara.auth")

RESET_TOKEN_TTL_MINUTES = 30
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL_RE.match(value):
        raise ValueError("Enter a valid email address")
    return value


class SignupRequest(BaseModel):
    business_name: str = Field(min_length=1, max_length=255)
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=255)

    _validate = field_validator("email")(_validate_email)


class LoginRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str

    _validate = field_validator("email")(_validate_email)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(max_length=255)

    _validate = field_validator("email")(_validate_email)


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=255)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str
    role: str
    tenant_id: str


class UserOut(BaseModel):
    email: str
    role: str
    tenant_id: str


def _check_signup_rate_limit(request: Request) -> None:
    enforce_signup_limits(request)


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(
    body: SignupRequest, db: Session = Depends(get_db), _rate_limit: None = Depends(_check_signup_rate_limit)
) -> AuthResponse:
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    tenant = Tenant(name=body.business_name, plan="free")
    db.add(tenant)
    db.flush()

    user = User(tenant_id=tenant.id, email=email, role="owner", password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return AuthResponse(access_token=token, email=user.email, role=user.role, tenant_id=user.tenant_id)


def _check_login_rate_limit(request: Request, body: LoginRequest) -> None:
    enforce_login_limits(request, body.email.lower())


@router.post("/login", response_model=AuthResponse)
def login(
    body: LoginRequest, db: Session = Depends(get_db), _rate_limit: None = Depends(_check_login_rate_limit)
) -> AuthResponse:
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user)
    return AuthResponse(access_token=token, email=user.email, role=user.role, tenant_id=user.tenant_id)


@router.get("/me", response_model=UserOut)
def me(user: AuthenticatedUser = Depends(current_user)) -> UserOut:
    return UserOut(email=user.email, role=user.role, tenant_id=user.tenant_id)


@router.get("/tenant", response_model=TenantOut)
def get_tenant(user: AuthenticatedUser = Depends(current_user), db: Session = Depends(get_db)) -> TenantOut:
    """Return the authenticated user's tenant, including the widget_key needed to build embed snippets."""
    tenant = db.get(Tenant, user.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    return TenantOut.model_validate(tenant)


def _check_forgot_password_rate_limit(request: Request, body: ForgotPasswordRequest) -> None:
    enforce_forgot_password_limits(request, body.email.lower())


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    body: ForgotPasswordRequest,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(_check_forgot_password_rate_limit),
) -> dict[str, str]:
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        raw_token = secrets.token_urlsafe(32)
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_reset_token(raw_token),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=RESET_TOKEN_TTL_MINUTES),
            )
        )
        db.commit()
        # No email provider is wired up yet to actually deliver this token to
        # the requester -- logging it (with or without the email) is not an
        # acceptable stand-in delivery channel: anyone who can read the logs
        # could use it to reset the account's password during its TTL.
        # Password reset is effectively non-functional until a real email
        # provider is integrated (separate, larger piece of work). This logs
        # only the internal user id -- never the raw token or the email --
        # so reset activity is still visible to an operator without leaking
        # any secret or PII.
        logger.info("Password reset requested for user_id=%s", user.id)

    # Always return the same response so this endpoint can't be used to
    # enumerate registered email addresses.
    return {"status": "if_account_exists_reset_instructions_were_sent"}


def _check_reset_password_rate_limit(request: Request) -> None:
    enforce_reset_password_limits(request)


@router.post("/reset-password")
def reset_password(
    body: ResetPasswordRequest,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(_check_reset_password_rate_limit),
) -> dict[str, str]:
    token_hash = hash_reset_token(body.token)
    record = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    now = datetime.now(timezone.utc)
    if record is None or record.used_at is not None or record.expires_at.replace(tzinfo=timezone.utc) < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")

    user = db.get(User, record.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")

    user.password_hash = hash_password(body.new_password)
    # Revokes every session token issued before this moment -- see the
    # password_changed_at check in auth.current_user.
    user.password_changed_at = now
    record.used_at = now
    db.commit()
    return {"status": "password_updated"}
