"""Read-only data lookups for the "Ask DigiDara" dashboard assistant.

The model calls these as tools instead of guessing from one fixed summary,
so "today's outbound calls" or "answered calls for campaign X" get an exact
number. Every query is scoped to the caller's own tenant, nothing here can
change data, and personal details (names, phones, emails, summaries,
transcripts) are returned only when `allow_personal` is True -- admins always,
other roles only when an admin has turned that on in Settings.
"""

from __future__ import annotations

import datetime
import json
from typing import Any, Callable

ANSWERED_SQL = "COALESCE(l.call_status,l.status) IN ('completed','answered','in-progress')"
QUALIFIED_SQL = "(l.qualification IN ('hot','warm','qualified') OR l.lead_status IN ('hot','warm','qualified'))"
MAX_ROWS = 20

_DATE = {"type": "string", "description": "YYYY-MM-DD, inclusive. Omit for no limit."}
_CALL_FILTERS = {
    "date_from": _DATE,
    "date_to": _DATE,
    "direction": {"type": "string", "enum": ["inbound", "outbound"]},
    "campaign": {"type": "string", "description": "Campaign name or part of it."},
    "language": {"type": "string", "enum": ["english", "tamil"]},
    "answered_only": {"type": "boolean"},
}

TOOLS: list[dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "call_stats",
        "description": "Counts and averages for this workspace's calls: total, answered, not answered, "
                       "qualified leads, average duration and AI latency, Tamil/English split, cost. "
                       "Use for any 'how many calls' question; pass dates for today/yesterday/this week.",
        "parameters": {"type": "object", "properties": {
            **_CALL_FILTERS,
            "group_by": {"type": "string", "enum": ["none", "campaign", "day", "direction", "status", "language"]},
        }},
    }},
    {"type": "function", "function": {
        "name": "list_calls",
        "description": "Recent individual calls (newest first) with status, duration, campaign and lead tier.",
        "parameters": {"type": "object", "properties": {
            **_CALL_FILTERS, "limit": {"type": "integer", "maximum": MAX_ROWS},
        }},
    }},
    {"type": "function", "function": {
        "name": "call_detail",
        "description": "One call by its id: outcome, summary and the end of the transcript.",
        "parameters": {"type": "object", "properties": {"call_id": {"type": "integer"}}, "required": ["call_id"]},
    }},
    {"type": "function", "function": {
        "name": "leads",
        "description": "Lead pipeline from each customer's latest answered call: counts per tier "
                       "(hot/warm/cold) and the top leads.",
        "parameters": {"type": "object", "properties": {
            "tier": {"type": "string", "enum": ["hot", "warm", "cold"]},
            "limit": {"type": "integer", "maximum": MAX_ROWS},
        }},
    }},
    {"type": "function", "function": {
        "name": "customers",
        "description": "Customer counts (total, by language, by source, added in a date range) and, "
                       "with a search term, matching customers and their latest call.",
        "parameters": {"type": "object", "properties": {
            "search": {"type": "string", "description": "Name, phone or email fragment."},
            "date_from": _DATE, "date_to": _DATE,
        }},
    }},
    {"type": "function", "function": {
        "name": "campaigns",
        "description": "Every campaign with its direction, status, phone number, call count and qualified leads.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "billing_usage",
        "description": "Plan, subscription status, renewal date, monthly call limit, calls used this "
                       "billing period, and provider cost for a date range.",
        "parameters": {"type": "object", "properties": {"date_from": _DATE, "date_to": _DATE}},
    }},
]

PERSONAL_DATA_REFUSAL = (
    "personal details are hidden for your role; an admin can allow them in Settings"
)


def _plain(value: Any) -> Any:
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat(sep=" ") if isinstance(value, datetime.datetime) else value.isoformat()
    if hasattr(value, "is_finite"):  # Decimal from SUM/AVG/ROUND
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def _rows(cursor) -> list[dict[str, Any]]:
    return [{k: _plain(v) for k, v in row.items()} for row in cursor.fetchall()]


def _limit(args: dict, default: int = 10) -> int:
    try:
        return max(1, min(int(args.get("limit") or default), MAX_ROWS))
    except (TypeError, ValueError):
        return default


def _valid_date(value: Any) -> str | None:
    try:
        return datetime.date.fromisoformat(str(value)).isoformat() if value else None
    except ValueError:
        return None


def _call_where(tenant_id: int, args: dict) -> tuple[str, list[Any]]:
    where, params = ["l.tenant_id=%s"], [tenant_id]
    if date_from := _valid_date(args.get("date_from")):
        where.append("l.created_at >= %s"); params.append(date_from)
    if date_to := _valid_date(args.get("date_to")):
        where.append("l.created_at < %s + INTERVAL 1 DAY"); params.append(date_to)
    if args.get("direction") in ("inbound", "outbound"):
        where.append("COALESCE(l.call_direction,'outbound')=%s"); params.append(args["direction"])
    if args.get("language") in ("english", "tamil"):
        where.append("LOWER(l.language)=%s"); params.append(args["language"])
    if args.get("campaign"):
        where.append("c.campaign_name LIKE %s"); params.append(f"%{args['campaign']}%")
    if args.get("answered_only"):
        where.append(ANSWERED_SQL)
    return " AND ".join(where), params


def call_stats(cursor, tenant_id: int, args: dict, allow_personal: bool) -> dict:
    where, params = _call_where(tenant_id, args)
    group = {
        "campaign": "COALESCE(c.campaign_name,'(no campaign)')",
        "day": "DATE(l.created_at)",
        "direction": "COALESCE(l.call_direction,'outbound')",
        "status": "COALESCE(l.call_status,l.status)",
        "language": "LOWER(l.language)",
    }.get(args.get("group_by") or "none")
    select = f"""COUNT(*) total_calls,
        SUM(CASE WHEN {ANSWERED_SQL} THEN 1 ELSE 0 END) answered,
        SUM(CASE WHEN {ANSWERED_SQL} THEN 0 ELSE 1 END) not_answered,
        SUM(CASE WHEN {QUALIFIED_SQL} THEN 1 ELSE 0 END) qualified_leads,
        ROUND(AVG(NULLIF(l.duration,0))) avg_duration_seconds,
        ROUND(AVG(NULLIF(l.avg_response_latency_ms,0))) avg_latency_ms,
        SUM(CASE WHEN LOWER(l.language)='tamil' THEN 1 ELSE 0 END) tamil,
        SUM(CASE WHEN LOWER(l.language)='english' THEN 1 ELSE 0 END) english,
        ROUND(COALESCE(SUM(l.estimated_openai_cost_usd),0)+COALESCE(SUM(l.estimated_telephony_cost_usd),0),4) cost_usd"""
    base = f"FROM call_logs l LEFT JOIN campaigns c ON c.id=l.campaign_id AND c.tenant_id=l.tenant_id WHERE {where}"
    if group:
        cursor.execute(f"SELECT {group} AS grp, {select} {base} GROUP BY grp ORDER BY total_calls DESC LIMIT 31", params)
        return {"filters": args, "groups": _rows(cursor)}
    cursor.execute(f"SELECT {select} {base}", params)
    return {"filters": args, **(_rows(cursor) or [{}])[0]}


def list_calls(cursor, tenant_id: int, args: dict, allow_personal: bool) -> dict:
    where, params = _call_where(tenant_id, args)
    personal = ", cu.name customer_name, cu.phone customer_phone, l.quick_summary" if allow_personal else ""
    cursor.execute(
        f"""SELECT l.id call_id, l.created_at, COALESCE(l.call_direction,'outbound') direction,
               COALESCE(l.call_status,l.status) status, l.duration duration_seconds, l.language,
               c.campaign_name, l.qualification, l.lead_score, l.conversation_end_reason{personal}
            FROM call_logs l
            LEFT JOIN campaigns c ON c.id=l.campaign_id AND c.tenant_id=l.tenant_id
            LEFT JOIN customers cu ON cu.id=l.customer_id AND cu.tenant_id=l.tenant_id
            WHERE {where} ORDER BY l.id DESC LIMIT {_limit(args)}""",
        params,
    )
    return {"calls": _rows(cursor), **({} if allow_personal else {"note": PERSONAL_DATA_REFUSAL})}


def call_detail(cursor, tenant_id: int, args: dict, allow_personal: bool) -> dict:
    cursor.execute(
        """SELECT l.id call_id, l.created_at, COALESCE(l.call_direction,'outbound') direction,
               COALESCE(l.call_status,l.status) status, l.duration duration_seconds, l.language,
               c.campaign_name, l.qualification, l.lead_score, l.outcome, l.conversation_end_reason,
               l.avg_response_latency_ms, cu.name customer_name, cu.phone customer_phone,
               l.summary, l.transcript
            FROM call_logs l
            LEFT JOIN campaigns c ON c.id=l.campaign_id AND c.tenant_id=l.tenant_id
            LEFT JOIN customers cu ON cu.id=l.customer_id AND cu.tenant_id=l.tenant_id
            WHERE l.tenant_id=%s AND l.id=%s""",
        (tenant_id, args.get("call_id")),
    )
    rows = _rows(cursor)
    if not rows:
        return {"error": "No call with that id in this workspace."}
    row = rows[0]
    transcript = row.pop("transcript") or ""
    if allow_personal:
        row["transcript_end"] = transcript[-1500:]
    else:
        for key in ("customer_name", "customer_phone", "summary"):
            row.pop(key, None)
        row["note"] = PERSONAL_DATA_REFUSAL
    return row


_LATEST_LEADS = """FROM (
        SELECT l.customer_id, l.id call_id, l.created_at, l.lead_score,
               CASE WHEN l.qualification IN ('hot','warm','cold') THEN l.qualification
                    WHEN COALESCE(l.lead_score,0)>=70 THEN 'hot'
                    WHEN COALESCE(l.lead_score,0)>=40 THEN 'warm' ELSE 'cold' END tier,
               ROW_NUMBER() OVER (PARTITION BY l.customer_id ORDER BY l.created_at DESC, l.id DESC) rnk
        FROM call_logs l
        WHERE l.tenant_id=%s AND l.customer_id IS NOT NULL
          AND l.status='completed' AND COALESCE(l.duration,0)>0
    ) x WHERE x.rnk=1"""


def leads(cursor, tenant_id: int, args: dict, allow_personal: bool) -> dict:
    cursor.execute(f"SELECT x.tier, COUNT(*) total {_LATEST_LEADS} GROUP BY x.tier", (tenant_id,))
    counts = {row["tier"]: int(row["total"]) for row in cursor.fetchall()}
    result: dict[str, Any] = {"counts": {t: counts.get(t, 0) for t in ("hot", "warm", "cold")}}
    tier = args.get("tier") if args.get("tier") in ("hot", "warm", "cold") else None
    personal = ", cu.name customer_name, cu.phone customer_phone, cu.investigated_course" if allow_personal else ""
    joined = _LATEST_LEADS.replace(
        "WHERE x.rnk=1", "LEFT JOIN customers cu ON cu.id=x.customer_id AND cu.tenant_id=%s WHERE x.rnk=1",
    )
    cursor.execute(
        f"""SELECT x.call_id, x.created_at last_call_at, x.tier, x.lead_score{personal}
            {joined} {"AND x.tier=%s" if tier else ""}
            ORDER BY COALESCE(x.lead_score,0) DESC LIMIT {_limit(args)}""",
        (tenant_id, tenant_id, tier) if tier else (tenant_id, tenant_id),
    )
    result["top_leads"] = _rows(cursor)
    if not allow_personal:
        result["note"] = PERSONAL_DATA_REFUSAL
    return result


def customers(cursor, tenant_id: int, args: dict, allow_personal: bool) -> dict:
    cursor.execute(
        """SELECT COUNT(*) total,
               SUM(CASE WHEN LOWER(language)='tamil' THEN 1 ELSE 0 END) tamil,
               SUM(CASE WHEN LOWER(language)='english' THEN 1 ELSE 0 END) english,
               SUM(CASE WHEN source='inbound' THEN 1 ELSE 0 END) from_inbound,
               SUM(CASE WHEN COALESCE(source,'outbound')<>'inbound' THEN 1 ELSE 0 END) from_outbound
           FROM customers WHERE tenant_id=%s AND deleted_at IS NULL""",
        (tenant_id,),
    )
    result: dict[str, Any] = {"totals": (_rows(cursor) or [{}])[0]}
    date_from, date_to = _valid_date(args.get("date_from")), _valid_date(args.get("date_to"))
    if date_from or date_to:
        cursor.execute(
            """SELECT COUNT(*) added FROM customers WHERE tenant_id=%s AND deleted_at IS NULL
               AND created_at >= COALESCE(%s,'1970-01-01') AND created_at < COALESCE(%s,'2999-01-01') + INTERVAL 1 DAY""",
            (tenant_id, date_from, date_to),
        )
        result["added_in_range"] = (_rows(cursor) or [{}])[0].get("added", 0)
    if args.get("search"):
        if not allow_personal:
            result["note"] = PERSONAL_DATA_REFUSAL
            return result
        term = f"%{args['search']}%"
        cursor.execute(
            """SELECT cu.id, cu.name, cu.phone, cu.email, cu.language, cu.investigated_course, cu.created_at,
                      (SELECT COUNT(*) FROM call_logs l WHERE l.customer_id=cu.id AND l.tenant_id=cu.tenant_id) calls,
                      (SELECT MAX(l.created_at) FROM call_logs l WHERE l.customer_id=cu.id AND l.tenant_id=cu.tenant_id) last_call_at
               FROM customers cu WHERE cu.tenant_id=%s AND cu.deleted_at IS NULL
                 AND (cu.name LIKE %s OR cu.phone LIKE %s OR cu.email LIKE %s)
               ORDER BY cu.id DESC LIMIT 10""",
            (tenant_id, term, term, term),
        )
        result["matches"] = _rows(cursor)
    return result


def campaigns(cursor, tenant_id: int, args: dict, allow_personal: bool) -> dict:
    cursor.execute(
        f"""SELECT c.id, c.campaign_name, c.status, COALESCE(c.call_direction,'outbound') direction,
               c.phone_number, COUNT(l.id) calls,
               SUM(CASE WHEN {ANSWERED_SQL} THEN 1 ELSE 0 END) answered,
               SUM(CASE WHEN {QUALIFIED_SQL} THEN 1 ELSE 0 END) qualified_leads
            FROM campaigns c LEFT JOIN call_logs l ON l.campaign_id=c.id AND l.tenant_id=c.tenant_id
            WHERE c.tenant_id=%s GROUP BY c.id ORDER BY c.id DESC LIMIT 50""",
        (tenant_id,),
    )
    return {"campaigns": _rows(cursor)}


def billing_usage(cursor, tenant_id: int, args: dict, allow_personal: bool) -> dict:
    cursor.execute(
        """SELECT plan_code, subscription_status, monthly_call_limit, current_period_start, current_period_end
           FROM tenants WHERE id=%s""",
        (tenant_id,),
    )
    plan = (_rows(cursor) or [{}])[0]
    cursor.execute(
        """SELECT COUNT(*) calls_this_period FROM call_logs
           WHERE tenant_id=%s AND created_at >= COALESCE(%s, DATE_FORMAT(CURDATE(),'%%Y-%%m-01'))""",
        (tenant_id, plan.get("current_period_start")),
    )
    plan.update((_rows(cursor) or [{}])[0])
    where, params = _call_where(tenant_id, {k: args.get(k) for k in ("date_from", "date_to")})
    cursor.execute(
        f"""SELECT ROUND(COALESCE(SUM(l.estimated_openai_cost_usd),0),4) ai_cost_usd,
               ROUND(COALESCE(SUM(l.estimated_telephony_cost_usd),0),4) telephony_cost_usd,
               COALESCE(SUM(l.duration),0) call_seconds
            FROM call_logs l WHERE {where}""",
        params,
    )
    plan["usage"] = (_rows(cursor) or [{}])[0]
    return plan


HANDLERS: dict[str, Callable[..., dict]] = {
    "call_stats": call_stats, "list_calls": list_calls, "call_detail": call_detail,
    "leads": leads, "customers": customers, "campaigns": campaigns, "billing_usage": billing_usage,
}


def run_tool(cursor, tenant_id: int, name: str, raw_args: str, allow_personal: bool) -> str:
    """Run one tool call; always returns JSON text (errors included) for the model."""
    handler = HANDLERS.get(name)
    if not handler:
        return json.dumps({"error": f"unknown tool {name}"})
    try:
        args = json.loads(raw_args or "{}")
        if not isinstance(args, dict):
            args = {}
        return json.dumps(handler(cursor, tenant_id, args, allow_personal), default=str, ensure_ascii=False)
    except Exception as exc:
        print(f"[Dashboard assistant] tool {name} failed: {type(exc).__name__}: {exc}")
        return json.dumps({"error": "lookup failed"})
