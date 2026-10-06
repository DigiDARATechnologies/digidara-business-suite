"""Top-bar notification bell: recent activity in this workspace (read-only).

Built from call_logs, so there is nothing extra to store; "unread" is
tracked in the browser from the time the user last opened the bell.
"""

from fastapi import APIRouter, Depends

from app.api.auth import current_user
from app.database.db import get_db

router = APIRouter(tags=["Notifications"])

FAILED = ("failed", "busy", "no-answer", "canceled", "cancelled")


def _event(row: dict) -> dict | None:
    status = (row.get("st") or "").lower()
    who = row.get("customer_name") or "A caller"
    campaign = row.get("campaign_name") or "a campaign"
    inbound = (row.get("call_direction") or "") == "inbound"
    if status == "completed" and (row.get("qualification") or "") in ("hot", "warm"):
        kind, title = "lead", f"{row['qualification'].title()} lead: {who}"
    elif status == "completed" and not int(row.get("duration") or 0):
        kind, title = "failed", f"Call to {who} not answered"
    elif status == "completed":
        kind, title = "call", f"{'Inbound' if inbound else 'Outbound'} call with {who} completed"
    elif status in FAILED:
        kind, title = "failed", f"Call to {who} {status.replace('-', ' ')}"
    else:
        return None
    detail = f"{campaign} · {int(row.get('duration') or 0)}s"
    return {"id": row["id"], "kind": kind, "title": title, "detail": detail,
            "at": str(row.get("created_at") or ""), "link": f"/calls/{row['id']}"}


@router.get("/notifications")
def notifications(user=Depends(current_user), db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        """SELECT l.id, l.created_at, COALESCE(l.call_status,l.status) st, l.call_direction,
                  l.duration, l.qualification, cu.name customer_name, c.campaign_name
           FROM call_logs l
           LEFT JOIN customers cu ON cu.id=l.customer_id AND cu.tenant_id=l.tenant_id
           LEFT JOIN campaigns c ON c.id=l.campaign_id AND c.tenant_id=l.tenant_id
           WHERE l.tenant_id=%s AND l.created_at >= NOW() - INTERVAL 7 DAY
           ORDER BY l.id DESC LIMIT 40""",
        (user["tenant_id"],),
    )
    events = [e for e in (_event(r) for r in cur.fetchall()) if e]
    return {"notifications": events[:20]}
