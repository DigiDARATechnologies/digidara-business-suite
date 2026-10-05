"""A tenant's branches / contact points, always given to the live-call model.

Exact contact facts (address, phone, hours) must never depend on retrieval:
call 238 (2026-10-05) asked for the office address three times, the
transcript-keyword lookup missed every time, and the model said it had no
address. These rows are short and go into every call's session instructions
in full, with the rules for answering when a tenant has several branches.
"""

from __future__ import annotations

from typing import Any, Optional

FIELDS = ("name", "city", "address", "phone", "hours", "map_url", "sort_order")


def list_branches(db: Any, tenant_id: int) -> list[dict]:
    cursor = db.cursor()
    cursor.execute(
        """SELECT id, name, city, address, phone, hours, map_url, sort_order
           FROM tenant_branches WHERE tenant_id=%s ORDER BY sort_order, id""",
        (tenant_id,),
    )
    return list(cursor.fetchall() or [])


def create_branch(db: Any, tenant_id: int, data: dict) -> dict:
    cursor = db.cursor()
    cursor.execute(
        """INSERT INTO tenant_branches
               (tenant_id, name, city, address, phone, hours, map_url, sort_order)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (tenant_id, data["name"], data["city"], data["address"], data.get("phone"),
         data.get("hours"), data.get("map_url"), int(data.get("sort_order") or 0)),
    )
    db.commit()
    branch_id = cursor.lastrowid
    return next(row for row in list_branches(db, tenant_id) if row["id"] == branch_id)


def update_branch(db: Any, tenant_id: int, branch_id: int, data: dict) -> Optional[dict]:
    cursor = db.cursor()
    cursor.execute(
        """UPDATE tenant_branches SET name=%s, city=%s, address=%s, phone=%s,
               hours=%s, map_url=%s, sort_order=%s
           WHERE id=%s AND tenant_id=%s""",
        (data["name"], data["city"], data["address"], data.get("phone"), data.get("hours"),
         data.get("map_url"), int(data.get("sort_order") or 0), branch_id, tenant_id),
    )
    db.commit()
    return next((row for row in list_branches(db, tenant_id) if row["id"] == branch_id), None)


def delete_branch(db: Any, tenant_id: int, branch_id: int) -> bool:
    cursor = db.cursor()
    cursor.execute(
        "DELETE FROM tenant_branches WHERE id=%s AND tenant_id=%s", (branch_id, tenant_id),
    )
    deleted = cursor.rowcount > 0
    db.commit()
    return deleted


def build_branches_context(branches: list[dict]) -> str:
    """Session-instruction block for a tenant's branches ('' when none)."""
    lines = []
    for branch in branches:
        parts = [f"{branch['name']} ({branch['city']}): {branch['address']}"]
        if branch.get("phone"):
            parts.append(f"phone {branch['phone']}")
        if branch.get("hours"):
            parts.append(f"hours {branch['hours']}")
        lines.append("- " + "; ".join(parts))
    if not lines:
        return ""
    if len(lines) == 1:
        rule = (
            "This is the only location: give it directly whenever the caller asks "
            "for the address, office, branch, location, timing or contact number."
        )
    else:
        cities = sorted({str(b["city"]).strip() for b in branches if b.get("city")})
        rule = (
            "There are several locations. If the caller names a city or area, give "
            "that branch. If they don't, ask which city they are near"
            + (f" (we are in {', '.join(cities)})" if len(cities) <= 3 else "")
            + ". Never mix details from two branches."
        )
    return (
        "BUSINESS LOCATIONS AND CONTACT (approved, always current):\n"
        + "\n".join(lines)
        + "\n" + rule
        + " Never say you don't have the address or contact details. Offer to send "
        "the address on WhatsApp, since addresses are hard to catch by ear."
    )
