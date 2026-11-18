"""Controlled tenant provisioning and first-administrator assignment."""

from __future__ import annotations

import os
import re

import pymysql

from app.services.auth_service import WorkspaceRequiredError, hash_password
from app.services import entitlement_service


class WorkspaceConflictError(Exception):
    """A requested workspace identifier or administrator already exists."""


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:90] or "workspace"


_PUBLIC_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "outlook.com", "hotmail.com",
    "icloud.com", "protonmail.com", "aol.com", "live.com",
}


def _default_workspace_name(email: str, full_name: str) -> str:
    domain = email.split("@")[-1].lower()
    if domain and domain not in _PUBLIC_EMAIL_DOMAINS:
        return domain.split(".")[0].capitalize()
    first_name = (full_name or email.split("@")[0]).split(" ")[0]
    return f"{first_name}'s Workspace"


def _unique_slug(cursor, base: str) -> str:
    slug = _slugify(base)
    candidate = slug
    suffix = 1
    while True:
        cursor.execute("SELECT 1 FROM tenants WHERE slug=%s", (candidate,))
        if not cursor.fetchone():
            return candidate
        suffix += 1
        candidate = f"{slug}-{suffix}"


def _claimable_slugs() -> set:
    """Pre-provisioned (empty) workspaces that open signup may claim.

    BUG-010: any visitor could claim -- and rename -- ANY existing workspace that
    happened to have no users yet, just by typing its slug. Claiming is now an
    explicit operator decision: list the slug in WORKSPACE_CLAIMABLE_SLUGS
    (comma-separated). Empty by default, so no workspace is claimable."""
    return {value.strip().lower() for value in os.getenv("WORKSPACE_CLAIMABLE_SLUGS", "").split(",") if value.strip()}


def create_workspace_with_admin(
    db,
    *,
    tenant_name: str,
    workspace_slug: str,
    admin_name: str,
    admin_email: str,
    admin_password: str,
) -> dict:
    """Create or claim an empty workspace and atomically add its first admin."""
    cursor = db.cursor()
    slug = workspace_slug.strip().lower()
    email = admin_email.strip().lower()
    try:
        cursor.execute(
            "SELECT id FROM tenants WHERE slug=%s FOR UPDATE",
            (slug,),
        )
        existing = cursor.fetchone()
        if existing:
            if slug not in _claimable_slugs():
                raise WorkspaceConflictError("That workspace ID is already registered")
            tenant_id = int(existing["id"])
            cursor.execute(
                "SELECT COUNT(*) total FROM app_users WHERE tenant_id=%s",
                (tenant_id,),
            )
            if int((cursor.fetchone() or {}).get("total") or 0) != 0:
                raise WorkspaceConflictError("That workspace ID is already registered")
            trial_days, trial_calls = entitlement_service.trial_terms()
            cursor.execute(
                "UPDATE tenants SET name=%s,status='active',"
                " current_period_start=COALESCE(current_period_start,NOW()),"
                " current_period_end=COALESCE(current_period_end,DATE_ADD(NOW(),INTERVAL %s DAY)),"
                " monthly_call_limit=IF(current_period_end IS NULL,%s,monthly_call_limit),"
                " monthly_minute_limit=IF(current_period_end IS NULL,%s,monthly_minute_limit) WHERE id=%s",
                (tenant_name.strip(), trial_days, trial_calls, entitlement_service.trial_minutes(), tenant_id),
            )
        else:
            trial_days, trial_calls = entitlement_service.trial_terms()
            cursor.execute(
                "INSERT INTO tenants (name,slug,status,subscription_status,current_period_start,"
                "current_period_end,monthly_call_limit,monthly_minute_limit) "
                "VALUES (%s,%s,'active',%s,NOW(),DATE_ADD(NOW(),INTERVAL %s DAY),%s,%s)",
                (tenant_name.strip(), slug, entitlement_service.new_workspace_status(), trial_days, trial_calls,
                 entitlement_service.trial_minutes()),
            )
            tenant_id = int(cursor.lastrowid)

        cursor.execute(
            """INSERT INTO app_users
               (tenant_id,email,password_hash,full_name,role_code,is_active)
               VALUES (%s,%s,%s,%s,'admin',TRUE)""",
            (
                tenant_id,
                email,
                hash_password(admin_password),
                admin_name.strip(),
            ),
        )
        user_id = int(cursor.lastrowid)
        cursor.execute(
            """INSERT INTO tenant_memberships (user_id,tenant_id,role_code,status)
               VALUES (%s,%s,'admin','active')""",
            (user_id, tenant_id),
        )
        cursor.execute(
            """INSERT INTO audit_logs
               (tenant_id,actor_user_id,action,resource_type,resource_id,result)
               VALUES (%s,%s,'workspace_created','tenant',%s,'success')""",
            (tenant_id, user_id, str(tenant_id)),
        )
        db.commit()
    except WorkspaceConflictError:
        db.rollback()
        raise
    except pymysql.IntegrityError as exc:
        db.rollback()
        raise WorkspaceConflictError(
            "That workspace ID or administrator email is already registered"
        ) from exc
    except Exception:
        db.rollback()
        raise

    return {
        "id": user_id,
        "tenant_id": tenant_id,
        "tenant_name": tenant_name.strip(),
        "workspace_slug": slug,
        "email": email,
        "full_name": admin_name.strip(),
        "role_code": "admin",
    }


def find_or_create_user_via_google(db, *, email: str, full_name: str) -> dict:
    """Resolve a verified Google identity to an app_users row.

    - Exactly one active-tenant match: signs that user in.
    - No match: auto-provisions a brand-new workspace and admin account with
      no password (Google is that account's only sign-in method).
    - More than one match: the email is registered under multiple
      workspaces; Google sign-in has no workspace picker, so this fails
      closed and the caller should use password + workspace-ID sign-in
      instead, matching the same guardrail password login already applies.
    """
    email = email.strip().lower()
    cursor = db.cursor()
    cursor.execute(
        """SELECT u.id,u.tenant_id,u.email,u.full_name,u.role_code,u.is_active,
                  o.slug AS workspace_slug,o.name AS tenant_name,
                  COUNT(*) OVER() AS matching_accounts
           FROM app_users u
           JOIN tenants o ON o.id=u.tenant_id AND o.status='active'
           WHERE u.email=%s
           ORDER BY u.id LIMIT 1""",
        (email,),
    )
    existing = cursor.fetchone()
    if existing:
        if int(existing.get("matching_accounts") or 1) != 1:
            raise WorkspaceRequiredError()
        if not existing.get("is_active"):
            raise WorkspaceRequiredError()
        # The platform super-admin signs in with its password only.
        if existing.get("role_code") == "platform_admin":
            raise WorkspaceRequiredError()
        cursor.execute(
            "UPDATE app_users SET last_login_at=CURRENT_TIMESTAMP WHERE id=%s",
            (existing["id"],),
        )
        db.commit()
        return existing

    tenant_name = _default_workspace_name(email, full_name)
    try:
        slug = _unique_slug(cursor, tenant_name)
        trial_days, trial_calls = entitlement_service.trial_terms()
        cursor.execute(
            "INSERT INTO tenants (name,slug,status,subscription_status,current_period_start,"
            "current_period_end,monthly_call_limit,monthly_minute_limit) "
            "VALUES (%s,%s,'active',%s,NOW(),DATE_ADD(NOW(),INTERVAL %s DAY),%s,%s)",
            (tenant_name, slug, entitlement_service.new_workspace_status(), trial_days, trial_calls,
             entitlement_service.trial_minutes()),
        )
        tenant_id = int(cursor.lastrowid)
        cursor.execute(
            """INSERT INTO app_users
               (tenant_id,email,password_hash,full_name,role_code,is_active,last_login_at)
               VALUES (%s,%s,NULL,%s,'admin',TRUE,CURRENT_TIMESTAMP)""",
            (tenant_id, email, (full_name or email.split("@")[0]).strip()),
        )
        user_id = int(cursor.lastrowid)
        cursor.execute(
            """INSERT INTO tenant_memberships (user_id,tenant_id,role_code,status)
               VALUES (%s,%s,'admin','active')""",
            (user_id, tenant_id),
        )
        cursor.execute(
            """INSERT INTO audit_logs
               (tenant_id,actor_user_id,action,resource_type,resource_id,result)
               VALUES (%s,%s,'workspace_created_via_google','tenant',%s,'success')""",
            (tenant_id, user_id, str(tenant_id)),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "id": user_id,
        "tenant_id": tenant_id,
        "tenant_name": tenant_name,
        "workspace_slug": slug,
        "email": email,
        "full_name": (full_name or email.split("@")[0]).strip(),
        "role_code": "admin",
        "is_new_workspace": True,
    }
