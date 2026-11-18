"""Create or update the platform super-admin account.

Run on the server, inside the backend container:

    docker exec -it voice-ai-test-backend python -m app.manage_platform_admin adminadmin@digidaraadmin.com

The password is typed at a hidden prompt (twice) and only its hash is stored.
Running it again for the same email sets a new password, unlocks the account
and signs out every existing session. Add --disable to switch the account off.

The account has role_code "platform_admin": it can open only the Platform
admin pages (every workspace, user and payment) and none of a workspace's own
screens. It lives in the DigiDARA platform workspace (first existing ID in
PLATFORM_ADMIN_TENANT_IDS, else workspace 1) but is hidden from that
workspace's team list and seat count, and cannot use Forgot password or
Google sign-in -- only this command can set its password.
"""
from __future__ import annotations

import argparse
import getpass
import re
import sys

from app.api.platform_admin import PLATFORM_ADMIN_ROLE, platform_tenant_ids

MIN_PASSWORD_LENGTH = 10
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class SetupError(Exception):
    pass


def home_tenant_id(db) -> int:
    cursor = db.cursor()
    for tenant_id in sorted(platform_tenant_ids()) + [1]:
        cursor.execute("SELECT id FROM tenants WHERE id=%s AND status='active'", (tenant_id,))
        if cursor.fetchone():
            return tenant_id
    raise SetupError("No active platform workspace found (checked PLATFORM_ADMIN_TENANT_IDS and workspace 1).")


def upsert_platform_admin(db, email: str, password: str, full_name: str = "Platform Admin") -> str:
    """Returns "created" or "updated". Refuses to take over a normal workspace user."""
    from app.services.auth_service import hash_password

    email = email.strip().lower()
    if not EMAIL_PATTERN.match(email):
        raise SetupError("Enter a valid email address.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise SetupError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    cursor = db.cursor()
    cursor.execute("SELECT id, role_code FROM app_users WHERE email=%s", (email,))
    existing = cursor.fetchall() or []
    if any(row["role_code"] != PLATFORM_ADMIN_ROLE for row in existing):
        raise SetupError("This email already belongs to a workspace user. Use a different email for the platform admin.")
    password_hash = hash_password(password)
    if existing:
        cursor.execute(
            "UPDATE app_users SET password_hash=%s, is_active=1, failed_login_attempts=0, locked_until=NULL, "
            "password_changed_at=UTC_TIMESTAMP() WHERE id=%s",
            (password_hash, existing[0]["id"]),
        )
        result = "updated"
    else:
        cursor.execute(
            "INSERT INTO app_users (tenant_id, email, password_hash, full_name, role_code) VALUES (%s,%s,%s,%s,%s)",
            (home_tenant_id(db), email, password_hash, full_name, PLATFORM_ADMIN_ROLE),
        )
        result = "created"
    db.commit()
    return result


def workspace_id_for(db, email: str) -> str | None:
    """The Workspace ID (slug) to type on the sign-in page for this account."""
    cursor = db.cursor()
    cursor.execute(
        "SELECT t.slug FROM app_users u JOIN tenants t ON t.id=u.tenant_id WHERE u.email=%s AND u.role_code=%s",
        (email.strip().lower(), PLATFORM_ADMIN_ROLE),
    )
    row = cursor.fetchone()
    return row["slug"] if row else None


def disable_platform_admin(db, email: str) -> bool:
    cursor = db.cursor()
    cursor.execute(
        "UPDATE app_users SET is_active=0 WHERE email=%s AND role_code=%s",
        (email.strip().lower(), PLATFORM_ADMIN_ROLE),
    )
    db.commit()
    return cursor.rowcount > 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create or update the platform super-admin account.")
    parser.add_argument("email")
    parser.add_argument("--name", default="Platform Admin")
    parser.add_argument("--disable", action="store_true", help="switch the account off")
    args = parser.parse_args(argv)

    from app.database.db import get_db_connection

    db = get_db_connection()
    try:
        if args.disable:
            if disable_platform_admin(db, args.email):
                print(f"Disabled platform admin {args.email}.")
                return 0
            print(f"No platform admin account found for {args.email}.", file=sys.stderr)
            return 1
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match. Nothing changed.", file=sys.stderr)
            return 1
        result = upsert_platform_admin(db, args.email, password, args.name)
        workspace_id = workspace_id_for(db, args.email)
    except SetupError as exc:
        print(f"Error: {exc} Nothing changed.", file=sys.stderr)
        return 1
    finally:
        db.close()
    print(f"Platform admin {result}. Sign in at /login with:")
    print(f"  Workspace ID: {workspace_id}")
    print(f"  Work email:   {args.email.strip().lower()}")
    print("  Password:     the one you just typed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
