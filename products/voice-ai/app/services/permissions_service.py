"""Role permissions (Settings > Permissions), modelled on DigiDARA CRM's.

Two roles: `admin` always has every permission; `agent` is configurable per
workspace. Agent defaults reproduce the access agents had before this existed
(every agent-reachable endpoint used `current_user`), so nothing changes for a
workspace until an admin edits the grid. Admin-only areas (team, billing,
calling number, integrations, settings, data privacy) are not on the grid and
stay admin-only.

Only differences from the defaults are stored, in `role_permissions`
(tenant_id, role_code, page_key, action, allowed).
"""
from __future__ import annotations

from typing import Any

PERMISSION_PAGES: list[dict[str, Any]] = [
    {"key": "dashboard", "label": "Overview", "description": "Dashboard summary", "actions": ["view"]},
    {"key": "customers", "label": "Customers", "description": "Customer list and profiles", "actions": ["view", "create", "update", "delete"]},
    {"key": "campaigns", "label": "Campaigns", "description": "Campaign scripts and settings", "actions": ["view", "create", "update", "delete"]},
    {"key": "calls", "label": "Calls", "description": "Placing calls, live calls and call history", "actions": ["view", "place", "recordings", "terminate"]},
    {"key": "bulk_calling", "label": "Bulk Calling", "description": "Excel / Google Sheet calling runs", "actions": ["view", "run", "delete"]},
    {"key": "leads", "label": "Leads", "description": "Lead pipeline and scoring", "actions": ["view"]},
    {"key": "analytics", "label": "Analytics", "description": "Reports and trends", "actions": ["view"]},
    {"key": "knowledge_base", "label": "My Knowledge Base", "description": "Documents, synonyms and branches the AI answers from", "actions": ["view", "manage"]},
    {"key": "playground", "label": "Playground", "description": "Test conversations with the AI agent", "actions": ["use"]},
]

ACTION_LABELS = {
    "view": "View", "create": "Create", "update": "Edit", "delete": "Delete", "place": "Place calls",
    "recordings": "Play recordings", "terminate": "End live calls", "run": "Start runs", "manage": "Manage", "use": "Use",
}

ROLES = [
    {"key": "admin", "label": "Admin", "editable": False},
    {"key": "agent", "label": "Agent", "editable": True},
]

# Exactly what agents could do before permissions existed.
AGENT_DEFAULTS: dict[str, set[str]] = {
    "customers": {"view", "create", "update", "delete"},
    "campaigns": {"view", "create", "update", "delete"},
    "calls": {"view", "place", "recordings", "terminate"},
    "bulk_calling": {"view", "run", "delete"},
    "leads": {"view"},
}

_PAGE_ACTIONS = {page["key"]: set(page["actions"]) for page in PERMISSION_PAGES}


def is_known(page: str, action: str) -> bool:
    return action in _PAGE_ACTIONS.get(page, set())


def _overrides(db: Any, tenant_id: int, role: str) -> dict[tuple[str, str], bool]:
    cursor = db.cursor()
    cursor.execute(
        "SELECT page_key, action, allowed FROM role_permissions WHERE tenant_id=%s AND role_code=%s",
        (tenant_id, role),
    )
    return {(row["page_key"], row["action"]): bool(row["allowed"]) for row in cursor.fetchall()}


def matrix(db: Any, tenant_id: int, role: str) -> dict[str, dict[str, bool]]:
    if role == "admin":
        return {page["key"]: {action: True for action in page["actions"]} for page in PERMISSION_PAGES}
    overrides = _overrides(db, tenant_id, role)
    result: dict[str, dict[str, bool]] = {}
    for page in PERMISSION_PAGES:
        defaults = AGENT_DEFAULTS.get(page["key"], set()) if role == "agent" else set()
        result[page["key"]] = {
            action: overrides.get((page["key"], action), action in defaults) for action in page["actions"]
        }
        # An action without view is meaningless in the UI; view gates the page.
        if not result[page["key"]].get("view", True):
            result[page["key"]] = {action: False for action in page["actions"]}
    return result


def allowed(db: Any, user: dict, page: str, action: str) -> bool:
    if user.get("role_code") == "admin":
        return True
    if user.get("role_code") != "agent" or not is_known(page, action):
        return False
    return matrix(db, int(user["tenant_id"]), "agent")[page].get(action, False)


def save_agent_matrix(db: Any, tenant_id: int, permissions: dict[str, dict[str, bool]]) -> dict[str, dict[str, bool]]:
    """Store the agent grid; only values that differ from the defaults are kept."""
    cursor = db.cursor()
    cursor.execute("DELETE FROM role_permissions WHERE tenant_id=%s AND role_code='agent'", (tenant_id,))
    for page in PERMISSION_PAGES:
        chosen = permissions.get(page["key"]) or {}
        # Without "view" the page is hidden, so every other action is off too.
        page_visible = bool(chosen.get("view")) if "view" in page["actions"] else True
        for action in page["actions"]:
            value = page_visible and bool(chosen.get(action))
            if value != (action in AGENT_DEFAULTS.get(page["key"], set())):
                cursor.execute(
                    """INSERT INTO role_permissions (tenant_id, role_code, page_key, action, allowed)
                       VALUES (%s, 'agent', %s, %s, %s)""",
                    (tenant_id, page["key"], action, 1 if value else 0),
                )
    db.commit()
    return matrix(db, tenant_id, "agent")


def reset_agent_matrix(db: Any, tenant_id: int) -> dict[str, dict[str, bool]]:
    cursor = db.cursor()
    cursor.execute("DELETE FROM role_permissions WHERE tenant_id=%s AND role_code='agent'", (tenant_id,))
    db.commit()
    return matrix(db, tenant_id, "agent")


def configuration(db: Any, tenant_id: int) -> dict[str, Any]:
    return {
        "roles": ROLES,
        "pages": PERMISSION_PAGES,
        "action_labels": ACTION_LABELS,
        "permissions": {role["key"]: matrix(db, tenant_id, role["key"]) for role in ROLES},
        "defaults": {"agent": {page["key"]: sorted(AGENT_DEFAULTS.get(page["key"], set())) for page in PERMISSION_PAGES}},
    }
