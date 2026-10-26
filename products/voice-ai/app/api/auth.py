import calendar
import json
import os
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from app.database.db import get_db
from app.services.rate_limiter import limiter
from app.services.auth_service import (
    AccountLockedError,
    GoogleTokenError,
    InvalidCredentialsError,
    WorkspaceRequiredError,
    authenticate_user,
    decode_token,
    hash_password,
    issue_token,
    verify_google_id_token,
)
from app.services import workspace_service
from app.services import signup_abuse_service
from app.services import password_reset_service
from app.services.email_service import email_configured

router = APIRouter(tags=["Authentication"])

class AdminInput(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=190)
    password: str = Field(min_length=10, max_length=128)
    bootstrap_key: str | None = None

class LoginInput(BaseModel):
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=190)
    password: str
    workspace_slug: str | None = Field(
        default=None,
        min_length=3,
        max_length=100,
        pattern=r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$",
    )


class GoogleAuthInput(BaseModel):
    credential: str = Field(min_length=10)


class TeamMemberInput(AdminInput):
    role_code: str = Field(default="agent", pattern="^(admin|agent)$")


class TenantUpdateInput(BaseModel):
    name: str = Field(min_length=2, max_length=180)


class WorkspaceInput(BaseModel):
    tenant_name: str = Field(min_length=2, max_length=180)
    workspace_slug: str = Field(
        min_length=3,
        max_length=100,
        pattern=r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$",
    )
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=190)
    password: str = Field(min_length=10, max_length=128)
    captcha_token: str | None = None


def _require_bootstrap_key(value: str | None) -> None:
    expected = os.getenv("ADMIN_BOOTSTRAP_KEY", "")
    if (
        len(expected) < 12
        or not value
        or not secrets.compare_digest(value, expected)
    ):
        raise HTTPException(403, "Invalid bootstrap key")

MEMBER_ROLE_CODES = ("admin", "agent")


def _authenticated_user(authorization: str | None, db) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in to continue")
    try: claims = decode_token(authorization[7:])
    except Exception: raise HTTPException(401, "Session is invalid or expired")
    cur=db.cursor(); cur.execute("SELECT u.id,u.tenant_id,u.email,u.full_name,u.role_code,u.is_active,u.password_changed_at,o.name AS tenant_name,o.slug AS workspace_slug FROM app_users u JOIN tenants o ON o.id=u.tenant_id AND o.status='active' WHERE u.id=%s", (claims["sub"],)); user=cur.fetchone()
    if not user or not user["is_active"]: raise HTTPException(403, "Account access required")
    # A password reset signs the user out everywhere: tokens issued before the
    # change (stored in UTC) are no longer accepted.
    changed_at = user.pop("password_changed_at", None)
    if changed_at is not None and int(claims.get("iat") or 0) < calendar.timegm(changed_at.timetuple()):
        raise HTTPException(401, "Session is invalid or expired")
    if int(claims.get("tenant_id") or 0) != int(user["tenant_id"]):
        raise HTTPException(401, "Session is invalid or expired")
    return user


def current_admin(authorization: str | None = Header(default=None), db=Depends(get_db)):
    user = _authenticated_user(authorization, db)
    if user["role_code"] != "admin":
        raise HTTPException(403, "Administrator access required")
    return user


def current_user(authorization: str | None = Header(default=None), db=Depends(get_db)):
    """Any active team member (admin or agent) -- for day-to-day operational
    routes (customers/campaigns/calls/leads). Settings-adjacent routes
    (billing, team, integrations, security, audit logs) stay on
    current_admin, since those remain admin-only."""
    user = _authenticated_user(authorization, db)
    if user["role_code"] not in MEMBER_ROLE_CODES:
        raise HTTPException(403, "Team member access required")
    return user

def require_permission(*checks: tuple[str, str]):
    """Dependency: admin always passes; an agent needs at least one of the
    (page, action) permissions from Settings > Permissions. Agent defaults
    equal the old current_user access, so behaviour is unchanged until an
    admin edits the grid."""
    from app.services import permissions_service

    def dependency(user=Depends(current_user), db=Depends(get_db)):
        if not any(permissions_service.allowed(db, user, page, action) for page, action in checks):
            raise HTTPException(403, "Your role does not have permission for this. Ask an admin to allow it in Settings > Permissions.")
        return user

    return dependency


class AgentPermissionsInput(BaseModel):
    permissions: dict[str, dict[str, bool]]


@router.get("/permissions/me")
def my_permissions(user=Depends(current_user), db=Depends(get_db)):
    from app.services import permissions_service

    return {"role": user["role_code"], "permissions": permissions_service.matrix(db, int(user["tenant_id"]), user["role_code"])}


@router.get("/permissions")
def list_permissions(admin=Depends(current_admin), db=Depends(get_db)):
    from app.services import permissions_service

    return permissions_service.configuration(db, int(admin["tenant_id"]))


@router.put("/permissions/agent")
def save_agent_permissions(data: AgentPermissionsInput, admin=Depends(current_admin), db=Depends(get_db)):
    from app.services import permissions_service

    permissions_service.save_agent_matrix(db, int(admin["tenant_id"]), data.permissions)
    return permissions_service.configuration(db, int(admin["tenant_id"]))


@router.post("/permissions/agent/reset")
def reset_agent_permissions(admin=Depends(current_admin), db=Depends(get_db)):
    from app.services import permissions_service

    permissions_service.reset_agent_matrix(db, int(admin["tenant_id"]))
    return permissions_service.configuration(db, int(admin["tenant_id"]))


@router.get("/auth/status")
def auth_status(db=Depends(get_db)):
    cur=db.cursor(); cur.execute("SELECT COUNT(*) total FROM app_users WHERE role_code='admin' AND password_hash IS NOT NULL")
    return {"needs_admin_onboarding": int((cur.fetchone() or {}).get("total") or 0) == 0}

@router.post("/auth/bootstrap-admin")
def bootstrap_admin(data: AdminInput, db=Depends(get_db)):
    cur=db.cursor(); cur.execute("SELECT COUNT(*) total FROM app_users WHERE role_code='admin' AND password_hash IS NOT NULL")
    if int((cur.fetchone() or {}).get("total") or 0) != 0: raise HTTPException(409, "Administrator already exists")
    _require_bootstrap_key(data.bootstrap_key)
    cur.execute("SELECT id FROM tenants WHERE status='active' ORDER BY id LIMIT 1")
    tenant = cur.fetchone()
    if not tenant: raise HTTPException(503, "No active tenant is configured")
    tenant_id = int(tenant["id"])
    cur.execute("INSERT INTO app_users (tenant_id,email,password_hash,full_name,role_code) VALUES (%s,%s,%s,%s,'admin')", (tenant_id,data.email.lower(),hash_password(data.password),data.full_name.strip()))
    new_user_id = cur.lastrowid
    cur.execute("INSERT INTO tenant_memberships (user_id,tenant_id,role_code,status) VALUES (%s,%s,'admin','active')", (new_user_id, tenant_id))
    db.commit(); cur.execute("SELECT id,tenant_id,email,full_name,role_code FROM app_users WHERE id=%s",(new_user_id,)); user=cur.fetchone()
    return {"token":issue_token(user),"user":user}


@router.post("/auth/workspaces", status_code=201)
@limiter.limit("5/minute")
def create_workspace(request: Request, data: WorkspaceInput, db=Depends(get_db)):
    """Register a workspace and its first administrator."""
    try:
        signup_abuse_service.reject_disposable_email(data.email)
    except signup_abuse_service.DisposableEmailError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        signup_abuse_service.verify_captcha(data.captcha_token)
    except signup_abuse_service.CaptchaVerificationError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        user = workspace_service.create_workspace_with_admin(
            db,
            tenant_name=data.tenant_name,
            workspace_slug=data.workspace_slug,
            admin_name=data.full_name,
            admin_email=data.email,
            admin_password=data.password,
        )
    except workspace_service.WorkspaceConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"token": issue_token(user), "user": user, "requires_workspace_setup": True}

@router.post("/auth/login")
@limiter.limit("20/minute")
def login(request: Request, data: LoginInput, db=Depends(get_db)):
    try:
        user = authenticate_user(
            db, data.email, data.password, data.workspace_slug
        )
    except WorkspaceRequiredError:
        raise HTTPException(
            401,
            {
                "code": "workspace_required",
                "message": "Enter your workspace ID to continue",
            },
        )
    except AccountLockedError as exc:
        raise HTTPException(
            429,
            {
                "code": "account_locked",
                "message": "Sign-in temporarily unavailable. Try again later",
                "retry_after_seconds": exc.retry_after_seconds,
            },
            headers={"Retry-After": str(exc.retry_after_seconds)},
        )
    except InvalidCredentialsError as exc:
        detail = {
            "code": "invalid_credentials",
            "message": "Invalid email or password",
        }
        if exc.attempts_remaining is not None:
            detail["attempts_remaining"] = exc.attempts_remaining
        raise HTTPException(401, detail)
    return {"token":issue_token(user),"user":{k:user[k] for k in ("id","tenant_id","tenant_name","workspace_slug","email","full_name","role_code")}}

class ForgotPasswordInput(BaseModel):
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=190)


class ResetPasswordInput(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=10, max_length=128)


_FORGOT_REPLY = {
    "message": "If an account exists for that email, a reset link has been sent. "
               "Check your inbox and spam folder; the link expires in 30 minutes."
}


@router.post("/auth/forgot-password")
@limiter.limit("5/minute")
def forgot_password(request: Request, data: ForgotPasswordInput, db=Depends(get_db)):
    """Email a one-time reset link. The reply is the same whether or not the
    email has an account, so this can't be used to discover accounts."""
    # Checked before any account lookup, so the answer is the same for every email.
    if not email_configured():
        print("[PasswordReset] SMTP_HOST/SMTP_USER/SMTP_PASS not set; no reset email sent")
        raise HTTPException(503, "Password reset email is not set up yet. Contact your administrator.")
    try:
        password_reset_service.request_reset(db, data.email)
    except Exception as exc:  # never reveal which emails exist through errors
        print(f"[PasswordReset] could not send reset email: {type(exc).__name__}: {exc}")
    return _FORGOT_REPLY


@router.post("/auth/reset-password")
@limiter.limit("10/minute")
def reset_password(request: Request, data: ResetPasswordInput, db=Depends(get_db)):
    try:
        result = password_reset_service.reset_password(db, data.token, data.password)
    except password_reset_service.ResetTokenInvalid as exc:
        raise HTTPException(400, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"message": "Your password has been changed. Sign in with your new password.", **result}


@router.post("/auth/google")
@limiter.limit("20/minute")
def google_login(request: Request, data: GoogleAuthInput, db=Depends(get_db)):
    try:
        claims = verify_google_id_token(data.credential)
    except GoogleTokenError as exc:
        raise HTTPException(401, {"code": "invalid_google_credential", "message": str(exc)})
    try:
        user = workspace_service.find_or_create_user_via_google(
            db, email=claims["email"], full_name=claims["full_name"],
        )
    except WorkspaceRequiredError:
        raise HTTPException(
            401,
            {
                "code": "workspace_required",
                "message": "This email is registered under multiple workspaces. "
                "Sign in with your workspace ID and password instead.",
            },
        )
    return {"token": issue_token(user), "requires_workspace_setup": bool(user.get("is_new_workspace")), "user": {
        k: user[k] for k in
        ("id", "tenant_id", "tenant_name", "workspace_slug", "email", "full_name", "role_code")
    }}


@router.patch("/tenants/me")
def update_tenant(data: TenantUpdateInput, admin=Depends(current_admin), db=Depends(get_db)):
    """Renames the caller's own tenant. This name is what the AI
    introduces itself as on every live call (see build_greeting_instruction
    in conversation_policy_service.py), so a change here takes effect on
    the very next call — no redeploy needed."""
    name = data.name.strip()
    if len(name) < 2:
        raise HTTPException(422, "Enter a business name with at least 2 characters.")
    cur = db.cursor()
    cur.execute("UPDATE tenants SET name=%s WHERE id=%s", (name, admin["tenant_id"]))
    cur.execute(
        "INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,resource_id,result) "
        "VALUES (%s,%s,'tenant_renamed','tenant',%s,'success')",
        (admin["tenant_id"], admin["id"], str(admin["tenant_id"])),
    )
    db.commit()
    return {"tenant_name": name}


@router.post("/admin/users")
def create_admin(data: TeamMemberInput, admin=Depends(current_admin), db=Depends(get_db)):
    from app.services import plan_service
    try: plan_service.check_seat_available(db, admin["tenant_id"])
    except plan_service.PlanLimitError as exc: raise HTTPException(402, str(exc)) from exc
    cur=db.cursor()
    try: cur.execute("INSERT INTO app_users (tenant_id,email,password_hash,full_name,role_code) VALUES (%s,%s,%s,%s,%s)",(admin["tenant_id"],data.email.lower(),hash_password(data.password),data.full_name.strip(),data.role_code)); db.commit()
    except Exception: db.rollback(); raise HTTPException(409,"That email is already registered")
    new_id=cur.lastrowid
    cur.execute(
        "INSERT INTO tenant_memberships (user_id,tenant_id,role_code,status) VALUES (%s,%s,%s,'active')",
        (new_id, admin["tenant_id"], data.role_code),
    )
    cur.execute(
        "INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,resource_id,result,metadata_json) "
        "VALUES (%s,%s,'team_member_created','app_user',%s,'success',%s)",
        (admin["tenant_id"],admin["id"],str(new_id),json.dumps({"role_code": data.role_code})),
    ); db.commit()
    return {"message": f"{'Administrator' if data.role_code == 'admin' else 'Team member'} created"}


class GreetingPreviewInput(BaseModel):
    language: str = Field(pattern="^(english|tamil)$")


@router.post("/tenants/me/greeting-preview")
@limiter.limit("5/minute")
async def greeting_preview(request: Request, data: GreetingPreviewInput, admin=Depends(current_admin), db=Depends(get_db)):
    from app.services.greeting_preview_service import generate_preview
    try:
        return await generate_preview(db, admin["tenant_id"], data.language)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Could not prepare the greeting audio. Please try again or contact support.") from None
