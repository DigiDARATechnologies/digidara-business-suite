"""DigiDARA platform admin: every workspace (tenant) and its details.

Who may use it (everyone else gets 404 so the page's existence is not revealed):
- the dedicated super-admin account (role_code "platform_admin", created only
  with `python -m app.manage_platform_admin`), which can open nothing else; and
- admins of DigiDARA's own workspace (PLATFORM_ADMIN_TENANT_IDS,
  comma-separated, default "42").
"""
from __future__ import annotations

import json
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
    live = [r for r in out if r["status"] != DELETED_STATUS]
    summary = {
        "tenants": len(live),
        "deleted": len(out) - len(live),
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
        "minutes": minute_balance(db, tenant),
        "usage_by_day": usage_by_day(db, tenant_id),
        "call_tokens": call_token_breakdown(db, tenant_id),
        "gemini_live": gemini_live_status(db, tenant_id),
    }


def gemini_live_status(db, tenant_id: int) -> dict:
    """Whether this workspace's calls run on Gemini, and on whose key.
    enabled = the workspace has its own key; shared = it runs on the shared one."""
    from app.api.gemini_live import gemini_live_enabled_for
    from app.services import tenant_credentials_service as creds

    row = {}
    try:
        row = next((r for r in creds.list_credential_status(db, tenant_id) if r["provider"] == "gemini"), {})
    except Exception as exc:
        print(f"[Platform] gemini status unavailable: {type(exc).__name__}")
    own = bool(row.get("configured"))
    try:
        on = gemini_live_enabled_for(tenant_id, None, db)
    except Exception as exc:
        print(f"[Platform] gemini routing check failed: {type(exc).__name__}")
        on = False
    return {"available": True, "enabled": own, "shared": on and not own, "last_four": row.get("last_four")}


def _json_num(path: str) -> str:
    return f"CAST(COALESCE(JSON_UNQUOTE(JSON_EXTRACT(r.usage_data, '$.{path}')), '0') AS UNSIGNED)"


def call_token_breakdown(db, tenant_id: int, limit: int = 25) -> list[dict]:
    """Why a call used the tokens it did. OpenAI bills the instructions (policy,
    campaign, knowledge) plus the conversation so far again for every reply,
    so text-in tokens ~= replies x (instructions + history)."""
    cur = db.cursor()
    cur.execute(
        "SELECT l.id, l.created_at, l.language, COALESCE(l.duration,0) seconds, "
        "l.input_text_tokens, l.input_audio_tokens, l.output_text_tokens, l.output_audio_tokens, "
        "COALESCE(r.cached_input_text_tokens,0) cached_text_tokens, "
        f"{_json_num('prompt_estimate.total_estimated_tokens')} instruction_tokens, "
        f"{_json_num('latest_customer_turn_id')} caller_turns, "
        f"{_json_num('transcription_input_audio')} + {_json_num('transcription_output_text')} transcription_tokens, "
        "l.estimated_openai_cost_usd openai_usd "
        "FROM call_logs l JOIN realtime_usage r ON r.call_log_id = l.id "
        "WHERE l.tenant_id=%s ORDER BY l.id DESC LIMIT %s",
        (tenant_id, limit),
    )
    out = []
    for row in cur.fetchall() or []:
        text_in = int(row["input_text_tokens"] or 0)
        turns = int(row["caller_turns"] or 0)
        total = sum(int(row[k] or 0) for k in (
            "input_text_tokens", "input_audio_tokens", "output_text_tokens", "output_audio_tokens",
            "transcription_tokens"))
        out.append(_row({
            "id": int(row["id"]), "created_at": row["created_at"], "language": row["language"],
            "minutes": round(int(row["seconds"] or 0) / 60, 1),
            "caller_turns": turns,
            "instruction_tokens": int(row["instruction_tokens"] or 0),
            "text_in_tokens": text_in,
            "cached_pct": round(100 * int(row["cached_text_tokens"] or 0) / text_in) if text_in else 0,
            "tokens_per_turn": round(text_in / turns) if turns else None,
            "total_tokens": total,
            "openai_inr": round(float(row["openai_usd"] or 0) * USD_TO_INR, 2),
        }))
    return out


def minute_balance(db, tenant: dict) -> dict:
    """Minutes left this period, counted exactly as the call quota check does
    (entitlement_service.check_call_quota): plan limit + paid top-ups since the
    period start, minus each call rounded up to a whole minute."""
    from app.services import entitlement_service, plan_service

    since = entitlement_service._current_period_start(tenant, datetime.utcnow())
    used = plan_service.minutes_used(db, int(tenant["id"]), since)
    topup = plan_service.topup_minutes(db, int(tenant["id"]), since)
    limit = tenant.get("monthly_minute_limit")
    unlimited = tenant.get("plan_code") == "legacy" or not limit or int(limit) <= 0
    allowance = None if unlimited else int(limit) + topup
    return {
        "period_start": _iso(since), "plan_limit": None if unlimited else int(limit),
        "topup": topup, "allowance": allowance, "used": used, "unlimited": unlimited,
        "remaining": None if unlimited else max(0, allowance - used),
    }


# Days are shown in India time: call_logs stores UTC, and a UTC day would put
# a 9 pm IST call on the previous evening's row.
IST_OFFSET_MINUTES = 330
_IST_DAY = f"DATE(DATE_ADD({{col}}, INTERVAL {IST_OFFSET_MINUTES} MINUTE))"
USAGE_DAYS = 31


def usage_by_day(db, tenant_id: int, days: int = USAGE_DAYS) -> list[dict]:
    """Calls, minutes, tokens and cost per India-time day, newest first."""
    since = datetime.utcnow() - timedelta(days=days)
    cur = db.cursor()
    cur.execute(
        f"SELECT {_IST_DAY.format(col='l.created_at')} day, COUNT(*) calls, "
        "COALESCE(SUM(CEIL(GREATEST(COALESCE(l.duration,0),0)/60)),0) minutes, "
        "COALESCE(SUM(l.language='tamil'),0) tamil_calls, COALESCE(SUM(l.language='english'),0) english_calls, "
        "COALESCE(SUM(l.input_audio_tokens+l.output_audio_tokens+l.input_text_tokens+l.output_text_tokens),0) "
        "+ COALESCE(SUM(r.transcription_tokens),0) tokens, "
        "COALESCE(SUM(l.estimated_openai_cost_usd),0) openai_usd, "
        "COALESCE(SUM(l.estimated_telephony_cost_usd),0) telephony_usd "
        "FROM call_logs l LEFT JOIN ("
        "  SELECT call_log_id, "
        f"  SUM({_JSON_INT.format(key='transcription_input_audio')} + {_JSON_INT.format(key='transcription_output_text')}) transcription_tokens "
        "  FROM realtime_usage WHERE call_log_id IN (SELECT id FROM call_logs WHERE tenant_id=%s) GROUP BY call_log_id"
        ") r ON r.call_log_id = l.id "
        "WHERE l.tenant_id=%s AND l.created_at >= %s GROUP BY day",
        (tenant_id, tenant_id, since),
    )
    calls = {str(r["day"]): r for r in cur.fetchall() or []}
    cur.execute(
        f"SELECT {_IST_DAY.format(col='created_at')} day, "
        "COALESCE(SUM(CASE WHEN service='speech_synthesis' THEN estimated_cost_usd END),0) voice_usd, "
        "COALESCE(SUM(CASE WHEN service NOT IN ('speech_synthesis','realtime') THEN estimated_cost_usd END),0) other_ai_usd "
        "FROM shared_service_usage WHERE tenant_id=%s AND created_at >= %s GROUP BY day",
        (tenant_id, since),
    )
    shared = {str(r["day"]): r for r in cur.fetchall() or []}
    out = []
    for day in sorted(set(calls) | set(shared), reverse=True):
        c, s = calls.get(day) or {}, shared.get(day) or {}
        usd = {k: float(src.get(k) or 0) for k, src in (
            ("openai_usd", c), ("telephony_usd", c), ("voice_usd", s), ("other_ai_usd", s))}
        out.append({
            "day": day, "calls": int(c.get("calls") or 0), "minutes": int(c.get("minutes") or 0),
            "tamil_calls": int(c.get("tamil_calls") or 0), "english_calls": int(c.get("english_calls") or 0),
            "tokens": int(c.get("tokens") or 0),
            **{k.replace("_usd", "_inr"): round(v * USD_TO_INR, 2) for k, v in usd.items()},
            "total_inr": round(sum(usd.values()) * USD_TO_INR, 2),
        })
    return out


# ---------------------------------------------------------------- AI usage (tokens + cost) per workspace

TOKEN_FIELDS = (
    "input_audio_tokens", "output_audio_tokens", "input_text_tokens", "output_text_tokens",
    "transcription_tokens",
)
COST_FIELDS = ("openai_usd", "voice_usd", "telephony_usd", "other_ai_usd")


def usage_range(start: str | None, end: str | None) -> tuple[datetime, datetime]:
    """[start, end) in UTC. Defaults to this month; `end` is an inclusive day."""
    try:
        since = datetime.fromisoformat(start) if start else _month_start()
        until = datetime.fromisoformat(end) + timedelta(days=1) if end else datetime.utcnow() + timedelta(days=1)
    except ValueError:
        raise HTTPException(422, "Dates must look like 2026-11-01")
    if until <= since:
        raise HTTPException(422, "'To' must be on or after 'From'")
    return since, until


# Transcription (speech-to-text) tokens are billed by OpenAI but are not in
# call_logs' four token columns; they live in realtime_usage.usage_data.
_JSON_INT = "CAST(COALESCE(JSON_UNQUOTE(JSON_EXTRACT(usage_data, '$.{key}')), '0') AS UNSIGNED)"


def collect_tenant_usage(db, since: datetime, until: datetime) -> list[dict]:
    cur = db.cursor()
    cur.execute("SELECT id, name, slug FROM tenants ORDER BY id")
    tenants = cur.fetchall() or []
    cur.execute(
        "SELECT l.tenant_id, COUNT(*) calls, "
        "COALESCE(SUM(CEIL(GREATEST(COALESCE(l.duration,0),0)/60)),0) minutes, "
        "COALESCE(SUM(l.input_audio_tokens),0) input_audio_tokens, "
        "COALESCE(SUM(l.output_audio_tokens),0) output_audio_tokens, "
        "COALESCE(SUM(l.input_text_tokens),0) input_text_tokens, "
        "COALESCE(SUM(l.output_text_tokens),0) output_text_tokens, "
        "COALESCE(SUM(r.transcription_tokens),0) transcription_tokens, "
        "COALESCE(SUM(r.cached_tokens),0) cached_tokens, "
        "COALESCE(SUM(l.estimated_openai_cost_usd),0) openai_usd, "
        "COALESCE(SUM(l.estimated_telephony_cost_usd),0) telephony_usd "
        "FROM call_logs l LEFT JOIN ("
        "  SELECT call_log_id, "
        f"  SUM({_JSON_INT.format(key='transcription_input_audio')} + {_JSON_INT.format(key='transcription_output_text')}) transcription_tokens, "
        "   SUM(cached_input_audio_tokens + cached_input_text_tokens) cached_tokens "
        "  FROM realtime_usage GROUP BY call_log_id"
        ") r ON r.call_log_id = l.id "
        "WHERE l.created_at >= %s AND l.created_at < %s GROUP BY l.tenant_id",
        (since, until),
    )
    calls = {int(r["tenant_id"]): r for r in cur.fetchall() or []}
    # Everything else billed per workspace: voice synthesis (TTS) and other AI
    # requests (playground chat, post-call analysis, Q&A bank). The realtime
    # rows here duplicate call_logs' OpenAI cost, so they are left out.
    cur.execute(
        "SELECT tenant_id, "
        "COALESCE(SUM(CASE WHEN service='speech_synthesis' THEN estimated_cost_usd END),0) voice_usd, "
        "COALESCE(SUM(CASE WHEN service='speech_synthesis' AND unit='character' THEN quantity END),0) voice_characters, "
        "COALESCE(SUM(CASE WHEN service NOT IN ('speech_synthesis','realtime') THEN estimated_cost_usd END),0) other_ai_usd, "
        "COALESCE(SUM(CASE WHEN service NOT IN ('speech_synthesis','realtime') THEN 1 END),0) other_ai_requests "
        "FROM shared_service_usage WHERE created_at >= %s AND created_at < %s GROUP BY tenant_id",
        (since, until),
    )
    shared = {int(r["tenant_id"]): r for r in cur.fetchall() or []}

    own = platform_tenant_ids()
    out = []
    for t in tenants:
        tid = int(t["id"])
        c, s = calls.get(tid) or {}, shared.get(tid) or {}
        row: dict[str, Any] = {
            "id": tid, "name": t["name"], "slug": t["slug"], "is_own": tid in own,
            "calls": int(c.get("calls") or 0), "minutes": int(c.get("minutes") or 0),
            **{f: int(c.get(f) or 0) for f in TOKEN_FIELDS},
            "cached_tokens": int(c.get("cached_tokens") or 0),
            "openai_usd": float(c.get("openai_usd") or 0),
            "telephony_usd": float(c.get("telephony_usd") or 0),
            "voice_usd": float(s.get("voice_usd") or 0),
            "voice_characters": int(s.get("voice_characters") or 0),
            "other_ai_usd": float(s.get("other_ai_usd") or 0),
            "other_ai_requests": int(s.get("other_ai_requests") or 0),
        }
        row["total_tokens"] = sum(row[f] for f in TOKEN_FIELDS)
        row["total_usd"] = round(sum(row[f] for f in COST_FIELDS), 6)
        row["total_inr"] = round(row["total_usd"] * USD_TO_INR, 2)
        row["inr_per_minute"] = round(row["total_inr"] / row["minutes"], 2) if row["minutes"] else None
        out.append(row)
    out.sort(key=lambda r: (-r["total_usd"], -r["total_tokens"], r["id"]))
    return out


@router.get("/usage")
def tenant_usage(
    start: str | None = None, end: str | None = None,
    admin: dict = Depends(current_platform_admin), db=Depends(get_db),
):
    """Tokens and estimated provider cost for every workspace, ours included."""
    since, until = usage_range(start, end)
    rows = collect_tenant_usage(db, since, until)
    keys = ("calls", "minutes", *TOKEN_FIELDS, "cached_tokens", "total_tokens", *COST_FIELDS,
            "voice_characters", "other_ai_requests")
    totals = {k: sum(r[k] for r in rows) for k in keys}
    totals["total_usd"] = round(sum(r["total_usd"] for r in rows), 6)
    totals["total_inr"] = round(totals["total_usd"] * USD_TO_INR, 2)
    totals["own_total_inr"] = round(sum(r["total_inr"] for r in rows if r["is_own"]), 2)
    return {
        "from": since.date().isoformat(), "to": (until - timedelta(days=1)).date().isoformat(),
        "usd_to_inr": USD_TO_INR, "totals": totals, "tenants": rows,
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


PAYMENT_EVENT_TYPES = ("payment.captured", "order.paid", "subscription.charged", "payment.failed",
                       "payment.refunded", "refund.processed", "refund.created")


def _from_unix(value: Any) -> datetime | None:
    try:
        return datetime.utcfromtimestamp(int(value)) if value else None
    except (TypeError, ValueError, OverflowError):
        return None


def _razorpay_payments(db) -> dict[str, dict]:
    """Every Razorpay payment seen in the signed webhooks we stored, one entry per
    payment ID (order.paid, payment.captured and subscription.charged often
    describe the same payment). This is the record of money actually charged."""
    cur = db.cursor()
    placeholders = ",".join(["%s"] * len(PAYMENT_EVENT_TYPES))
    cur.execute(
        f"SELECT event_type, payload_json, created_at FROM payment_webhook_events "
        f"WHERE event_type IN ({placeholders}) ORDER BY id",
        PAYMENT_EVENT_TYPES,
    )
    payments: dict[str, dict] = {}
    for event in cur.fetchall() or []:
        try:
            body = (json.loads(event.get("payload_json") or "{}") or {}).get("payload") or {}
        except (TypeError, ValueError):
            continue
        entity = (body.get("payment") or {}).get("entity") or {}
        payment_id = entity.get("id")
        if not payment_id:
            continue
        subscription = (body.get("subscription") or {}).get("entity") or {}
        order = (body.get("order") or {}).get("entity") or {}
        known = payments.setdefault(payment_id, {"id": payment_id, "notes": {}, "status": None})
        notes = {}
        for source in (order, subscription, entity):
            notes.update({k: v for k, v in (source.get("notes") or {}).items() if v not in (None, "")})
        known["notes"].update(notes)
        status = str(entity.get("status") or "")
        # Never let a later "failed"/"authorized" echo downgrade a captured payment.
        if known["status"] != "captured" or status in ("refunded", "captured"):
            known["status"] = status or known["status"]
        known.update({
            "amount_paise": int(entity.get("amount") or known.get("amount_paise") or 0),
            "refunded_paise": max(int(entity.get("amount_refunded") or 0), int(known.get("refunded_paise") or 0)),
            "email": entity.get("email") or known.get("email"),
            "phone": entity.get("contact") or known.get("phone"),
            "method": entity.get("method") or known.get("method"),
            "order_id": entity.get("order_id") or order.get("id") or known.get("order_id"),
            "subscription_id": entity.get("subscription_id") or subscription.get("id") or known.get("subscription_id"),
            "date": _from_unix(entity.get("created_at")) or known.get("date") or event.get("created_at"),
        })
    return payments


def _lookup(db, sql: str) -> dict[str, dict]:
    cur = db.cursor()
    cur.execute(sql)
    return {str(r["ref"]): r for r in cur.fetchall() or [] if r.get("ref")}


def collect_payments(db) -> tuple[list[dict], list[dict]]:
    """(payments, recurring records). Payments are real charges, newest first;
    recurring records are plan subscriptions and number slots with list prices."""
    from app.services import plan_service

    cur = db.cursor()
    cur.execute("SELECT id, name FROM tenants")
    names = {int(r["id"]): r["name"] for r in cur.fetchall() or []}
    subs = _lookup(db, "SELECT razorpay_subscription_id ref, tenant_id, plan_code FROM subscriptions")
    slots = _lookup(db, "SELECT razorpay_subscription_id ref, tenant_id, id FROM number_slots")
    buttons = _lookup(db, "SELECT binding ref, tenant_id, product FROM subscription_button_checkouts")
    topups = _lookup(db, "SELECT razorpay_order_id ref, tenant_id, minutes FROM minute_topups")
    pages = _lookup(db, "SELECT razorpay_payment_id ref, tenant_id, product, status FROM payment_page_payments")

    def tenant(tid: Any) -> tuple[int | None, str | None]:
        try:
            tid = int(tid)
        except (TypeError, ValueError):
            return None, None
        return (tid, names.get(tid)) if tid in names else (None, None)

    payments: list[dict] = []
    rzp = _razorpay_payments(db)
    for p in rzp.values():
        notes, sub_id, order_id = p["notes"], p.get("subscription_id"), p.get("order_id")
        sub, slot, button = subs.get(str(sub_id)), slots.get(str(sub_id)), buttons.get(str(sub_id))
        topup, page = topups.get(str(order_id)), pages.get(p["id"])
        tid, tname = tenant(next((x for x in (
            notes.get("tenant_id"), (sub or {}).get("tenant_id"), (slot or {}).get("tenant_id"),
            (button or {}).get("tenant_id"), (topup or {}).get("tenant_id"), (page or {}).get("tenant_id"),
        ) if x not in (None, "")), None))
        kind = notes.get("kind")
        if slot or kind == "phone_number" or (button or {}).get("product") == "phone_number":
            ptype, detail = "number_slot", "Dedicated number"
        elif topup or kind == "minute_pack":
            ptype, detail = "minute_topup", f"{(topup or {}).get('minutes') or notes.get('minutes') or ''} minutes".strip()
        elif sub or button or kind == "plan" or notes.get("plan_code"):
            ptype, detail = "plan_subscription", (sub or {}).get("plan_code") or notes.get("plan_code") or (button or {}).get("product")
        else:
            ptype, detail = "payment_page", (page or {}).get("product") or notes.get("product")
        captured = p["status"] in ("captured", "refunded")
        payments.append(_row({
            "key": f"rzp-{p['id']}", "date": p.get("date"), "type": ptype, "detail": detail,
            "tenant_id": tid, "tenant_name": tname, "amount_paise": p["amount_paise"],
            "refunded_paise": p["refunded_paise"] if captured else 0, "status": p["status"],
            "reference": p["id"], "subscription_id": sub_id, "email": p.get("email"), "phone": p.get("phone"),
            "method": p.get("method"), "counts_as_received": captured,
        }))
    seen_orders = {p.get("order_id") for p in rzp.values() if p.get("order_id")}
    cur.execute("SELECT id, tenant_id, minutes, amount_paise, status, source, razorpay_order_id, paid_at, created_at "
                "FROM minute_topups WHERE status='paid'")
    for r in cur.fetchall() or []:
        if r.get("razorpay_order_id") in seen_orders:
            continue  # already listed from its Razorpay payment
        tid, tname = tenant(r.get("tenant_id"))
        manual = r.get("source") != "razorpay"
        payments.append(_row({
            "key": f"topup-{r['id']}", "date": r.get("paid_at") or r.get("created_at"),
            "type": "manual_credit" if manual else "minute_topup",
            "detail": f"{int(r.get('minutes') or 0)} minutes" + (" (added by admin)" if manual else ""),
            "tenant_id": tid, "tenant_name": tname, "amount_paise": int(r.get("amount_paise") or 0),
            "refunded_paise": 0, "status": "paid", "reference": r.get("razorpay_order_id"), "subscription_id": None,
            "email": None, "phone": None, "method": None, "counts_as_received": not manual,
        }))
    payments.sort(key=lambda p: str(p.get("date") or ""), reverse=True)

    cur.execute("SELECT code, price_inr_paise FROM plans")
    plan_prices = {str(r["code"]): int(r.get("price_inr_paise") or 0) for r in cur.fetchall() or []}
    recurring: list[dict] = []
    cur.execute("SELECT id, tenant_id, plan_code, razorpay_subscription_id, status, current_period_end, created_at "
                "FROM subscriptions")
    for r in cur.fetchall() or []:
        tid, tname = tenant(r.get("tenant_id"))
        recurring.append(_row({
            "key": f"sub-{r['id']}", "date": r.get("created_at"), "type": "plan_subscription",
            "detail": r.get("plan_code"), "tenant_id": tid, "tenant_name": tname,
            "list_price_paise": plan_prices.get(str(r.get("plan_code")), 0), "status": r.get("status"),
            "reference": r.get("razorpay_subscription_id"), "valid_until": r.get("current_period_end"),
        }))
    slot_price = plan_service.phone_number_price_paise()
    cur.execute("SELECT id, tenant_id, source, status, razorpay_subscription_id, paid_until, created_at FROM number_slots")
    for r in cur.fetchall() or []:
        tid, tname = tenant(r.get("tenant_id"))
        recurring.append(_row({
            "key": f"slot-{r['id']}", "date": r.get("created_at"), "type": "number_slot",
            "detail": f"slot #{r['id']} ({r.get('source')})", "tenant_id": tid, "tenant_name": tname,
            "list_price_paise": slot_price, "status": r.get("status"),
            "reference": r.get("razorpay_subscription_id"), "valid_until": r.get("paid_until"),
        }))
    recurring.sort(key=lambda p: str(p.get("date") or ""), reverse=True)
    return payments, recurring


def _net(p: dict) -> int:
    return p["amount_paise"] - p.get("refunded_paise", 0) if p["counts_as_received"] else 0


def payment_summary(payments: list[dict], recurring: list[dict]) -> dict:
    month = datetime.utcnow().strftime("%Y-%m")
    active = [r for r in recurring if r["status"] == "active"]
    return {
        "received_this_month_paise": sum(_net(p) for p in payments if str(p.get("date") or "").startswith(month)),
        "received_all_time_paise": sum(_net(p) for p in payments),
        "refunded_paise": sum(p.get("refunded_paise", 0) for p in payments),
        "payments_received": sum(1 for p in payments if p["counts_as_received"]),
        "failed_payments": sum(1 for p in payments if p["status"] == "failed"),
        "unmatched_payments": sum(1 for p in payments if p["counts_as_received"] and not p["tenant_id"]),
        "active_subscriptions": sum(1 for r in active if r["type"] == "plan_subscription"),
        "active_number_slots": sum(1 for r in active if r["type"] == "number_slot"),
        "monthly_recurring_paise": sum(r["list_price_paise"] for r in active),
    }


@router.get("/payments")
def list_payments(admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """Real Razorpay charges (from the signed webhooks we store) plus admin
    minute credits, and every plan subscription / number slot record."""
    payments, recurring = collect_payments(db)
    return {"summary": payment_summary(payments, recurring), "payments": payments, "recurring": recurring}


def _month_keys(count: int = 12) -> list[str]:
    now = datetime.utcnow()
    keys, year, month = [], now.year, now.month
    for _ in range(count):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return list(reversed(keys))


@router.get("/dashboard")
def dashboard(admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """One-screen overview of the whole platform."""
    payments, recurring = collect_payments(db)
    months = _month_keys()
    first = f"{months[0]}-01"
    now = datetime.utcnow()
    cur = db.cursor()

    cur.execute("SELECT id, name, slug, subscription_status, current_period_end, created_at FROM tenants ORDER BY id DESC")
    tenants = cur.fetchall() or []
    def ended(value: Any) -> bool:
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value.replace("Z", ""))
            except ValueError:
                return False
        return isinstance(value, datetime) and value < now

    trial_over = [t for t in tenants if t["subscription_status"] == "trialing" and ended(t.get("current_period_end"))]
    cur.execute("SELECT COUNT(*) total, SUM(is_active=1) active, "
                "SUM(last_login_at >= %s) recent FROM app_users WHERE role_code<>'platform_admin'",
                (now - timedelta(days=30),))
    users = cur.fetchone() or {}
    cur.execute(
        "SELECT DATE_FORMAT(created_at, '%%Y-%%m') month, COUNT(*) calls, "
        "COALESCE(SUM(CEIL(GREATEST(COALESCE(duration,0),0)/60)),0) minutes, "
        "COALESCE(SUM(estimated_openai_cost_usd),0) openai_usd "
        "FROM call_logs WHERE created_at >= %s GROUP BY month", (first,),
    )
    usage = {r["month"]: r for r in cur.fetchall() or []}
    cur.execute("SELECT DATE_FORMAT(created_at, '%%Y-%%m') month, COALESCE(SUM(estimated_cost_usd),0) usd "
                "FROM shared_service_usage WHERE created_at >= %s AND service='speech_synthesis' GROUP BY month", (first,))
    voice = {r["month"]: float(r["usd"] or 0) for r in cur.fetchall() or []}

    revenue = {m: 0 for m in months}
    for p in payments:
        key = str(p.get("date") or "")[:7]
        if key in revenue:
            revenue[key] += _net(p)
    signups = {m: 0 for m in months}
    for t in tenants:
        key = str(_iso(t.get("created_at")) or "")[:7]
        if key in signups:
            signups[key] += 1
    series = [{
        "month": m,
        "revenue_inr": round(revenue[m] / 100, 2),
        "new_workspaces": signups[m],
        "calls": int((usage.get(m) or {}).get("calls") or 0),
        "minutes": int((usage.get(m) or {}).get("minutes") or 0),
        "ai_cost_inr": round((float((usage.get(m) or {}).get("openai_usd") or 0) + voice.get(m, 0.0)) * USD_TO_INR, 2),
    } for m in months]
    this_month = series[-1]

    return {
        "workspaces": {
            "total": len(tenants),
            "paid": sum(1 for t in tenants if t["subscription_status"] == "active"),
            "trials_running": sum(1 for t in tenants if t["subscription_status"] == "trialing") - len(trial_over),
            "trials_ended": len(trial_over),
            "pending_approval": sum(1 for t in tenants if t["subscription_status"] == "pending_approval"),
            "new_this_month": this_month["new_workspaces"],
        },
        "users": {"total": int(users.get("total") or 0), "active": int(users.get("active") or 0),
                  "signed_in_30_days": int(users.get("recent") or 0)},
        "this_month": {"calls": this_month["calls"], "minutes": this_month["minutes"],
                       "ai_cost_inr": this_month["ai_cost_inr"]},
        "payments": payment_summary(payments, recurring),
        "monthly": series,
        "recent_payments": [p for p in payments if p["counts_as_received"]][:8],
        "pending_workspaces": [_row({k: t[k] for k in ("id", "name", "slug", "created_at")})
                               for t in tenants if t["subscription_status"] == "pending_approval"][:8],
        "newest_workspaces": [_row({k: t[k] for k in ("id", "name", "slug", "subscription_status", "created_at")})
                              for t in tenants[:8]],
    }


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


class DeleteIn(BaseModel):
    confirm_slug: str = Field(min_length=1, max_length=100)


DELETED_STATUS = "deleted"


def delete_blockers(db, tenant: dict) -> list[str]:
    """Reasons a workspace must not be deleted yet (empty list = safe)."""
    from app.services import number_slot_service

    tid = int(tenant["id"])
    reasons = []
    if tid in platform_tenant_ids():
        reasons.append("This is DigiDARA's own workspace.")
    if tenant.get("subscription_status") == "active":
        reasons.append("It is on a paid plan: cancel the Razorpay subscription and let it end first.")
    if number_slot_service.numbers_held(db, tid):
        reasons.append("It still holds phone numbers: release them first (inbound calls would keep ringing).")
    if number_slot_service.live_slot_count(db, tid):
        reasons.append("It has active number slots: end them first.")
    return reasons


@router.post("/tenants/{tenant_id}/delete")
def delete_workspace(tenant_id: int, body: DeleteIn, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """Close a workspace: nobody can sign in to it and it can place no calls.

    A soft delete on purpose: calls, payments and usage stay for accounting
    and audit (two usage tables also refuse a hard delete by foreign key).
    """
    cur = db.cursor()
    cur.execute("SELECT id, slug, status, subscription_status FROM tenants WHERE id=%s", (tenant_id,))
    tenant = cur.fetchone()
    if not tenant:
        raise HTTPException(404, "Workspace not found")
    if tenant["status"] == DELETED_STATUS:
        raise HTTPException(409, "This workspace is already deleted.")
    if body.confirm_slug.strip() != tenant["slug"]:
        raise HTTPException(422, "Type the workspace slug exactly to confirm.")
    reasons = delete_blockers(db, tenant)
    if reasons:
        raise HTTPException(409, "Cannot delete yet. " + " ".join(reasons))
    _close_workspace(db, tenant, admin)
    db.commit()
    return {"message": f"Workspace {tenant['slug']} deleted. Its users are signed out and it can no longer place calls."}


def _close_workspace(db, tenant: dict, admin: dict) -> None:
    cur = db.cursor()
    cur.execute(
        "UPDATE tenants SET status=%s, subscription_status='canceled' WHERE id=%s",
        (DELETED_STATUS, int(tenant["id"])),
    )
    cur.execute("UPDATE app_users SET is_active=0 WHERE tenant_id=%s", (int(tenant["id"]),))
    _log(db, int(tenant["id"]), admin, "workspace_deleted",
         f"slug={tenant['slug']} was {tenant['subscription_status']}")


BULK_DELETE_CONFIRM = "DELETE"
BULK_DELETE_MAX = 100


class BulkDeleteIn(BaseModel):
    tenant_ids: list[int] = Field(min_length=1, max_length=BULK_DELETE_MAX)
    confirm: str = Field(max_length=20)


@router.post("/tenants/bulk-delete")
def bulk_delete_workspaces(body: BulkDeleteIn, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """Delete several workspaces at once. Each one goes through the same safety
    checks as a single delete; refused ones are reported, the rest are closed."""
    if body.confirm.strip() != BULK_DELETE_CONFIRM:
        raise HTTPException(422, f"Type {BULK_DELETE_CONFIRM} to confirm.")
    cur = db.cursor()
    results = []
    for tenant_id in dict.fromkeys(body.tenant_ids):  # de-duplicate, keep order
        cur.execute("SELECT id, name, slug, status, subscription_status FROM tenants WHERE id=%s", (tenant_id,))
        tenant = cur.fetchone()
        if not tenant:
            results.append({"id": tenant_id, "deleted": False, "reason": "Workspace not found."})
            continue
        if tenant["status"] == DELETED_STATUS:
            results.append({"id": tenant_id, "name": tenant["name"], "deleted": False, "reason": "Already deleted."})
            continue
        reasons = delete_blockers(db, tenant)
        if reasons:
            results.append({"id": tenant_id, "name": tenant["name"], "deleted": False, "reason": " ".join(reasons)})
            continue
        _close_workspace(db, tenant, admin)
        db.commit()  # per workspace: one refusal never undoes the others
        results.append({"id": tenant_id, "name": tenant["name"], "deleted": True, "reason": ""})
    done = sum(1 for r in results if r["deleted"])
    return {"deleted": done, "refused": len(results) - done, "results": results}


class GeminiKeyIn(BaseModel):
    api_key: str = Field(min_length=20, max_length=200)


@router.post("/tenants/{tenant_id}/gemini-live")
def enable_gemini_live(tenant_id: int, body: GeminiKeyIn, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    """Save a Gemini key for one workspace: its calls and AI features then use
    this key instead of the shared one (see app/services/gemini_engine.py).
    A key saved on DigiDARA's own workspace is the shared key for every
    workspace that has none."""
    from app.services import tenant_credentials_service as creds

    _target(db, tenant_id)
    try:
        creds.set_credential(db, tenant_id, "gemini", {"api_key": body.api_key.strip()})
    except creds.CredentialEncryptionError as exc:
        raise HTTPException(503, str(exc)) from exc
    _log(db, tenant_id, admin, "gemini_live_enabled", "gemini key saved")
    db.commit()
    return {"message": "Gemini key saved: new calls from this workspace use it."}


@router.delete("/tenants/{tenant_id}/gemini-live")
def disable_gemini_live(tenant_id: int, admin: dict = Depends(current_platform_admin), db=Depends(get_db)):
    from app.services import tenant_credentials_service as creds

    _target(db, tenant_id)
    creds.delete_credential(db, tenant_id, "gemini")
    _log(db, tenant_id, admin, "gemini_live_disabled", "gemini key removed")
    db.commit()
    return {"message": "Gemini key removed: this workspace uses the shared Gemini key if there is one."}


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
