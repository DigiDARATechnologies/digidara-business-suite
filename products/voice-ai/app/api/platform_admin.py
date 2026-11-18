"""DigiDARA platform admin: every workspace (tenant) and its details.

Who may use it (everyone else gets 404 so the page's existence is not revealed):
- the dedicated super-admin account (role_code "platform_admin", created only
  with `python -m app.manage_platform_admin`), which can open nothing else; and
- admins of DigiDARA's own workspace (PLATFORM_ADMIN_TENANT_IDS,
  comma-separated, default "42").
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from app.api.auth import _authenticated_user
from app.database.db import get_db

router = APIRouter(prefix="/platform", tags=["Platform admin"])

USD_TO_INR = 85.0


def platform_tenant_ids() -> set[int]:
    raw = os.getenv("PLATFORM_ADMIN_TENANT_IDS", "42")
    return {int(x) for x in raw.replace(" ", "").split(",") if x.isdigit()}


PLATFORM_ADMIN_ROLE = "platform_admin"


def is_platform_admin(user: dict) -> bool:
    role = user.get("role_code")
    if role == PLATFORM_ADMIN_ROLE:
        return True
    return role == "admin" and int(user.get("tenant_id") or 0) in platform_tenant_ids()


def signed_in_user(authorization: str | None = Header(default=None), db=Depends(get_db)) -> dict:
    return _authenticated_user(authorization, db)


def current_platform_admin(user: dict = Depends(signed_in_user)) -> dict:
    if not is_platform_admin(user):
        raise HTTPException(404, "Not found")
    return user


def _month_start() -> datetime:
    return datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _iso(value: Any) -> Any:
    return value.isoformat() if isinstance(value, datetime) else value


def _row(d: dict) -> dict:
    return {k: (_iso(v) if not isinstance(v, (int, float, str, type(None), bool)) else v) for k, v in d.items()}


def _counts(db, table: str, extra: str = "", params: tuple = ()) -> dict[int, int]:
    cur = db.cursor()
    cur.execute(f"SELECT tenant_id, COUNT(*) n FROM {table} WHERE 1=1 {extra} GROUP BY tenant_id", params)
    return {int(r["tenant_id"]): int(r["n"]) for r in cur.fetchall() or []}


@router.get("/access")
def access(user: dict = Depends(signed_in_user)):
    return {"allowed": is_platform_admin(user), "platform_only": user.get("role_code") == PLATFORM_ADMIN_ROLE}


@router.get("/tenants")
def list_tenants(admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    from app.services import number_slot_service, plan_service

    month = _month_start()
    cur = db.cursor()
    cur.execute(
        "SELECT id, name, slug, status, subscription_status, plan_code, monthly_minute_limit, monthly_call_limit, "
        "current_period_end, created_at FROM tenants ORDER BY id"
    )
    tenants = cur.fetchall() or []
    users = _counts(db, "app_users", "AND is_active=1 AND role_code<>'platform_admin'")
    campaigns = _counts(db, "campaigns")
    customers = _counts(db, "customers", "AND deleted_at IS NULL")
    cur.execute(
        "SELECT tenant_id, COUNT(*) calls, COALESCE(SUM(CEIL(GREATEST(COALESCE(duration,0),0)/60)),0) minutes, "
        "COALESCE(SUM(estimated_openai_cost_usd),0) openai_usd, MAX(created_at) last_call "
        "FROM call_logs WHERE created_at >= %s GROUP BY tenant_id", (month,),
    )
    calls = {int(r["tenant_id"]): r for r in cur.fetchall() or []}
    cur.execute("SELECT tenant_id, MAX(created_at) last_call FROM call_logs GROUP BY tenant_id")
    last_ever = {int(r["tenant_id"]): r["last_call"] for r in cur.fetchall() or []}
    cur.execute(
        "SELECT tenant_id, COALESCE(SUM(estimated_cost_usd),0) usd FROM shared_service_usage "
        "WHERE created_at >= %s AND service='speech_synthesis' GROUP BY tenant_id", (month,),
    )
    voice_usd = {int(r["tenant_id"]): float(r["usd"]) for r in cur.fetchall() or []}
    cur.execute("SELECT tenant_id, MAX(last_login_at) last_login FROM app_users GROUP BY tenant_id")
    last_login = {int(r["tenant_id"]): r["last_login"] for r in cur.fetchall() or []}
    cur.execute("SELECT tenant_id, GROUP_CONCAT(email ORDER BY id SEPARATOR ', ') emails FROM app_users "
                "WHERE role_code='admin' AND is_active=1 GROUP BY tenant_id")
    owners = {int(r["tenant_id"]): r["emails"] for r in cur.fetchall() or []}

    out = []
    now = datetime.utcnow()
    for t in tenants:
        tid = int(t["id"])
        c = calls.get(tid) or {}
        limits = plan_service.limits_for_tenant(db, tid)
        cost_inr = (float(c.get("openai_usd") or 0) + voice_usd.get(tid, 0.0)) * USD_TO_INR
        period_end = t.get("current_period_end")
        out.append(_row({
            "id": tid, "name": t["name"], "slug": t["slug"], "status": t["status"],
            "subscription_status": t["subscription_status"], "plan_code": t["plan_code"],
            "effective_limits": "unlimited" if limits is None else limits["code"],
            "trial_or_period_end": period_end,
            "period_over": bool(period_end and period_end < now),
            "minute_limit": t["monthly_minute_limit"],
            "minutes_this_month": int(c.get("minutes") or 0),
            "topup_minutes": plan_service.topup_minutes(db, tid, month),
            "calls_this_month": int(c.get("calls") or 0),
            "last_call_at": last_ever.get(tid),
            "est_cost_inr_this_month": round(cost_inr, 2),
            "users": users.get(tid, 0), "campaigns": campaigns.get(tid, 0), "customers": customers.get(tid, 0),
            "number_slots": number_slot_service.live_slot_count(db, tid),
            "numbers_held": len(number_slot_service.numbers_held(db, tid)),
            "owner_emails": owners.get(tid, ""),
            "last_login_at": last_login.get(tid),
            "created_at": t["created_at"],
        }))
    summary = {
        "tenants": len(out),
        "active_paid": sum(1 for r in out if r["subscription_status"] == "active"),
        "trials_running": sum(1 for r in out if r["subscription_status"] == "trialing" and not r["period_over"]),
        "pending_approval": sum(1 for r in out if r["subscription_status"] == "pending_approval"),
        "calls_this_month": sum(r["calls_this_month"] for r in out),
        "minutes_this_month": sum(r["minutes_this_month"] for r in out),
        "est_cost_inr_this_month": round(sum(r["est_cost_inr_this_month"] for r in out), 2),
    }
    return {"summary": summary, "tenants": out}


@router.get("/tenants/{tenant_id}")
def tenant_detail(tenant_id: int, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    from app.services import number_slot_service

    cur = db.cursor()
    cur.execute(
        "SELECT id, name, slug, status, subscription_status, plan_code, monthly_minute_limit, monthly_call_limit, "
        "current_period_start, current_period_end, data_retention_days, created_at, updated_at FROM tenants WHERE id=%s",
        (tenant_id,),
    )
    tenant = cur.fetchone()
    if not tenant:
        raise HTTPException(404, "Workspace not found")
    cur.execute("SELECT id, full_name, email, role_code, is_active, last_login_at, created_at FROM app_users "
                "WHERE tenant_id=%s AND role_code<>'platform_admin' ORDER BY id", (tenant_id,))
    users = [_row(r) for r in cur.fetchall() or []]
    cur.execute("SELECT id, campaign_name, status, call_direction, created_at FROM campaigns WHERE tenant_id=%s "
                "ORDER BY id DESC", (tenant_id,))
    campaigns = [_row(r) for r in cur.fetchall() or []]
    cur.execute(
        "SELECT DATE_FORMAT(created_at, '%%Y-%%m') month, COUNT(*) calls, "
        "COALESCE(SUM(CEIL(GREATEST(COALESCE(duration,0),0)/60)),0) minutes, "
        "COALESCE(SUM(estimated_openai_cost_usd),0) openai_usd, "
        "SUM(language='tamil') tamil_calls, SUM(language='english') english_calls "
        "FROM call_logs WHERE tenant_id=%s GROUP BY month ORDER BY month DESC LIMIT 6", (tenant_id,),
    )
    months = [_row({**r, "openai_usd": float(r["openai_usd"] or 0), "minutes": int(r["minutes"] or 0),
                    "tamil_calls": int(r["tamil_calls"] or 0), "english_calls": int(r["english_calls"] or 0)})
              for r in cur.fetchall() or []]
    cur.execute(
        "SELECT id, status, call_direction, language, duration, lead_status, qualification, created_at "
        "FROM call_logs WHERE tenant_id=%s ORDER BY id DESC LIMIT 15", (tenant_id,),
    )
    recent_calls = [_row(r) for r in cur.fetchall() or []]
    cur.execute("SELECT plan_code, status, current_period_end, created_at FROM subscriptions WHERE tenant_id=%s "
                "ORDER BY id DESC LIMIT 10", (tenant_id,))
    subscriptions = [_row(r) for r in cur.fetchall() or []]
    cur.execute("SELECT minutes, amount_paise, status, source, paid_at, created_at FROM minute_topups WHERE tenant_id=%s "
                "ORDER BY id DESC LIMIT 10", (tenant_id,))
    topups = [_row(r) for r in cur.fetchall() or []]
    cur.execute("SELECT id, source, status, paid_until, cancel_at_period_end, ended_at, created_at FROM number_slots "
                "WHERE tenant_id=%s ORDER BY id DESC", (tenant_id,))
    slots = [_row(r) for r in cur.fetchall() or []]
    numbers = [r["provisioned_number"] for r in number_slot_service.numbers_held(db, tenant_id)]
    cur.execute("SELECT COUNT(*) n FROM customers WHERE tenant_id=%s AND deleted_at IS NULL", (tenant_id,))
    customers = int((cur.fetchone() or {}).get("n") or 0)
    return {
        "tenant": _row(tenant), "users": users, "campaigns": campaigns, "customers": customers,
        "usage_by_month": months, "recent_calls": recent_calls, "subscriptions": subscriptions,
        "minute_topups": topups, "number_slots": slots, "numbers": numbers,
    }


# ---------------------------------------------------------------- all users / all payments

@router.get("/users")
def list_users(admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """Every user in every workspace. Password hashes are never selected."""
    cur = db.cursor()
    cur.execute(
        "SELECT u.id, u.full_name, u.email, u.role_code, u.is_active, u.mfa_enabled, u.failed_login_attempts, "
        "(u.locked_until IS NOT NULL AND u.locked_until > CURRENT_TIMESTAMP) AS is_locked, "
        "u.last_login_at, u.created_at, t.id AS tenant_id, t.name AS tenant_name, t.slug AS tenant_slug, "
        "t.status AS tenant_status, t.subscription_status "
        "FROM app_users u LEFT JOIN tenants t ON t.id=u.tenant_id ORDER BY u.id DESC"
    )
    users = [
        _row({
            **r,
            "is_active": bool(r.get("is_active")), "mfa_enabled": bool(r.get("mfa_enabled")),
            "is_locked": bool(r.get("is_locked")), "failed_login_attempts": int(r.get("failed_login_attempts") or 0),
        })
        for r in cur.fetchall() or []
    ]
    cutoff = datetime.utcnow() - timedelta(days=30)

    def recent(value: Any) -> bool:
        try:
            return bool(value) and datetime.fromisoformat(str(value).replace("Z", "")) >= cutoff
        except ValueError:
            return False

    summary = {
        "users": len(users),
        "active": sum(1 for u in users if u["is_active"]),
        "admins": sum(1 for u in users if u["role_code"] == "admin"),
        "agents": sum(1 for u in users if u["role_code"] == "agent"),
        "logged_in_30_days": sum(1 for u in users if recent(u.get("last_login_at"))),
        "locked": sum(1 for u in users if u["is_locked"]),
    }
    return {"summary": summary, "users": users}


@router.get("/payments")
def list_payments(admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """Every payment record across workspaces, newest first.

    Payment Page payments and minute top-ups store the amount actually paid.
    Plan subscriptions and number slots store no charged amount, so they show
    the current list price, flagged with amount_is_list_price, and are left out
    of the "received" totals.
    """
    from app.services import plan_service

    cur = db.cursor()
    cur.execute("SELECT id, name FROM tenants")
    names = {int(r["id"]): r["name"] for r in cur.fetchall() or []}

    def payment(r: dict, tenant_key: str = "tenant_id", **fields: Any) -> dict:
        tid = r.get(tenant_key)
        return _row({
            "tenant_id": int(tid) if tid is not None else None,
            "tenant_name": names.get(int(tid)) if tid is not None else None,
            "email": None, "phone": None, "valid_until": None, **fields,
        })

    rows: list[dict] = []
    cur.execute(
        "SELECT id, razorpay_payment_id, product, amount_paise, email, phone, status, tenant_id, paid_until, "
        "created_at FROM payment_page_payments"
    )
    for r in cur.fetchall() or []:
        rows.append(payment(
            r, key=f"page-{r['id']}", date=r.get("created_at"), type="payment_page", detail=r.get("product"),
            amount_paise=int(r.get("amount_paise") or 0), amount_is_list_price=False, status=r.get("status"),
            reference=r.get("razorpay_payment_id"), email=r.get("email"), phone=r.get("phone"),
            valid_until=r.get("paid_until"), counts_as_received=True,
        ))
    cur.execute("SELECT id, tenant_id, minutes, amount_paise, status, source, razorpay_order_id, paid_at, created_at "
                "FROM minute_topups")
    for r in cur.fetchall() or []:
        rows.append(payment(
            r, key=f"topup-{r['id']}", date=r.get("paid_at") or r.get("created_at"), type="minute_topup",
            detail=f"{int(r.get('minutes') or 0)} minutes ({r.get('source')})",
            amount_paise=int(r.get("amount_paise") or 0), amount_is_list_price=False, status=r.get("status"),
            reference=r.get("razorpay_order_id"), counts_as_received=r.get("status") == "paid",
        ))
    cur.execute("SELECT code, price_inr_paise FROM plans")
    plan_prices = {str(r["code"]): int(r.get("price_inr_paise") or 0) for r in cur.fetchall() or []}
    cur.execute("SELECT id, tenant_id, plan_code, razorpay_subscription_id, status, current_period_end, created_at "
                "FROM subscriptions")
    for r in cur.fetchall() or []:
        rows.append(payment(
            r, key=f"sub-{r['id']}", date=r.get("created_at"), type="plan_subscription", detail=r.get("plan_code"),
            amount_paise=plan_prices.get(str(r.get("plan_code")), 0), amount_is_list_price=True,
            status=r.get("status"), reference=r.get("razorpay_subscription_id"),
            valid_until=r.get("current_period_end"), counts_as_received=False,
        ))
    slot_price = plan_service.phone_number_price_paise()
    cur.execute("SELECT id, tenant_id, source, status, razorpay_subscription_id, paid_until, created_at FROM number_slots")
    for r in cur.fetchall() or []:
        rows.append(payment(
            r, key=f"slot-{r['id']}", date=r.get("created_at"), type="number_slot",
            detail=f"slot #{r['id']} ({r.get('source')})", amount_paise=slot_price, amount_is_list_price=True,
            status=r.get("status"), reference=r.get("razorpay_subscription_id"),
            valid_until=r.get("paid_until"), counts_as_received=False,
        ))
    rows.sort(key=lambda p: str(p.get("date") or ""), reverse=True)

    month_prefix = datetime.utcnow().strftime("%Y-%m")
    received = [p for p in rows if p["counts_as_received"]]
    summary = {
        "received_all_time_paise": sum(p["amount_paise"] for p in received),
        "received_this_month_paise": sum(
            p["amount_paise"] for p in received if str(p.get("date") or "").startswith(month_prefix)
        ),
        "payments_recorded": len(received),
        "unmatched_payments": sum(1 for p in rows if p["type"] == "payment_page" and p["status"] == "unmatched"),
        "active_subscriptions": sum(1 for p in rows if p["type"] == "plan_subscription" and p["status"] == "active"),
        "active_number_slots": sum(1 for p in rows if p["type"] == "number_slot" and p["status"] == "active"),
    }
    return {"summary": summary, "payments": rows}


# ---------------------------------------------------------------- actions
# Each is recorded in the target workspace's audit log with the DigiDARA admin as actor.

class MinutesIn(BaseModel):
    minutes: int = Field(gt=0, le=100_000)
    note: str = Field(default="", max_length=120)


class SlotIn(BaseModel):
    months: int = Field(default=1, ge=1, le=24)


def _target(db, tenant_id: int) -> dict:
    cur = db.cursor()
    cur.execute("SELECT id, subscription_status FROM tenants WHERE id=%s", (tenant_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(404, "Workspace not found")
    return row


def _log(db, tenant_id: int, admin: dict, action: str, resource: str) -> None:
    cur = db.cursor()
    cur.execute(
        "INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,resource_id,result) "
        "VALUES (%s,%s,%s,'platform_admin',%s,'success')",
        (tenant_id, admin["id"], action, resource[:120]),
    )


@router.post("/tenants/{tenant_id}/approve")
def approve_signup(tenant_id: int, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """Start a pending workspace's free trial (14 days, trial minutes) from today."""
    from app.services import entitlement_service

    row = _target(db, tenant_id)
    if row["subscription_status"] != entitlement_service.PENDING_APPROVAL:
        raise HTTPException(409, "This workspace is not waiting for approval.")
    days, _calls = entitlement_service.trial_terms()
    minutes = entitlement_service.trial_minutes()
    cur = db.cursor()
    cur.execute(
        "UPDATE tenants SET subscription_status='trialing', current_period_start=UTC_TIMESTAMP(), "
        "current_period_end=DATE_ADD(UTC_TIMESTAMP(), INTERVAL %s DAY), monthly_minute_limit=%s, monthly_call_limit=0 "
        "WHERE id=%s",
        (days, minutes, tenant_id),
    )
    _log(db, tenant_id, admin, "signup_approved", f"trial {days}d / {minutes} min")
    db.commit()
    return {"message": f"Approved: {days}-day trial with {minutes} minutes started."}


@router.post("/tenants/{tenant_id}/minutes")
def add_minutes(tenant_id: int, body: MinutesIn, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """Add paid-to-DigiDARA minutes for this month (a manual top-up)."""
    _target(db, tenant_id)
    cur = db.cursor()
    cur.execute(
        "INSERT INTO minute_topups (tenant_id, minutes, amount_paise, status, source, paid_at) "
        "VALUES (%s,%s,0,'paid','manual',UTC_TIMESTAMP())",
        (tenant_id, body.minutes),
    )
    _log(db, tenant_id, admin, "minutes_added", f"{body.minutes} min {body.note}".strip())
    db.commit()
    return {"message": f"Added {body.minutes} minutes for this month."}


@router.post("/tenants/{tenant_id}/number-slots")
def grant_number_slot(tenant_id: int, body: SlotIn, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    from app.services import number_slot_service

    _target(db, tenant_id)
    out = number_slot_service.grant_manual(db, tenant_id, months=body.months)
    _log(db, tenant_id, admin, "number_slot_granted", f"slot {out['slot_id']} x{body.months} month(s)")
    db.commit()
    return {"message": f"Number slot #{out['slot_id']} paid until {out['paid_until']:%d %b %Y}."}


@router.post("/tenants/{tenant_id}/number-slots/{slot_id}/renew")
def renew_number_slot(tenant_id: int, slot_id: int, body: SlotIn, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    from app.services import number_slot_service

    _target(db, tenant_id)
    try:
        out = number_slot_service.grant_manual(db, tenant_id, months=body.months, slot_id=slot_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    _log(db, tenant_id, admin, "number_slot_renewed", f"slot {slot_id} x{body.months} month(s)")
    db.commit()
    return {"message": f"Number slot #{slot_id} paid until {out['paid_until']:%d %b %Y}."}


@router.post("/tenants/{tenant_id}/number-slots/{slot_id}/end")
def end_number_slot(tenant_id: int, slot_id: int, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    from app.services import number_slot_service

    cur = db.cursor()
    cur.execute("SELECT id FROM number_slots WHERE id=%s AND tenant_id=%s AND status='active'", (slot_id, tenant_id))
    if not cur.fetchone():
        raise HTTPException(404, "Active number slot not found.")
    released = number_slot_service.end_slot(db, slot_id)
    _log(db, tenant_id, admin, "number_slot_ended", f"slot {slot_id}; released {', '.join(released) or 'none'}")
    db.commit()
    return {"message": f"Slot #{slot_id} ended." + (f" Released {', '.join(released)}." if released else "")}
