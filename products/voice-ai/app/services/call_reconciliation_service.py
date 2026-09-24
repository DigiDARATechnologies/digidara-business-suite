"""Recover provider calls whose terminal webhook never reached the backend."""

from __future__ import annotations

import datetime
import os
import time
from typing import Any

from app.services import call_log_service
from app.services.telephony import get_telephony_provider
from app.services.telephony.status import map_plivo_status


TERMINAL_CALL_STATUSES = {"completed", "busy", "no-answer", "canceled", "failed"}

# BUG-016: GET /calls/logs runs this on EVERY poll (the Live Calls screen polls every
# few seconds), and each candidate cost a provider CDR request -- up to 10 per poll,
# the same calls asked about again and again. A call is now looked up at most once
# per cooldown; the cooldown is per process (a handful of workers at most).
_LOOKUP_COOLDOWN_SECONDS = max(5, int(os.getenv("RECONCILE_LOOKUP_COOLDOWN_SECONDS", "60") or 60))
_CANDIDATE_WINDOW = 50  # look past calls still cooling down so newer ones are never starved
_last_lookup: dict = {}


def reset_lookup_cooldown() -> None:
    _last_lookup.clear()


def _due_for_lookup(key: tuple, now: float) -> bool:
    last = _last_lookup.get(key)
    return last is None or now - last >= _LOOKUP_COOLDOWN_SECONDS


def _remember_lookup(key: tuple, now: float) -> None:
    _last_lookup[key] = now
    if len(_last_lookup) > 2000:  # keep the cache bounded
        cutoff = now - 10 * _LOOKUP_COOLDOWN_SECONDS
        for stale in [k for k, t in _last_lookup.items() if t < cutoff]:
            _last_lookup.pop(stale, None)


def reconcile_unstarted_provider_calls(
    conn: Any,
    tenant_id: int,
    *,
    provider: Any = None,
    minimum_age_seconds: int = 45,
    limit: int = 10,
) -> int:
    """Finalize answered calls that never established a provider media stream.

    The age guard avoids racing the normal answer -> DTMF -> stream startup path.
    Provider CDR state remains authoritative; a call is never finalized merely
    because it is old or because the local stream identifier is absent.
    """
    cutoff = datetime.datetime.now() - datetime.timedelta(
        seconds=max(30, min(int(minimum_age_seconds), 600))
    )
    cursor = conn.cursor()
    cursor.execute(
        """SELECT id,call_sid,provider_call_id
           FROM call_logs
           WHERE tenant_id=%s AND provider='plivo'
             AND COALESCE(call_status,status) IN
                 ('initiated','ringing','answered','in-progress','ongoing')
             AND provider_call_id IS NOT NULL
             AND provider_stream_id IS NULL
             AND answered_at IS NOT NULL AND answered_at < %s
           ORDER BY id ASC LIMIT %s""",
        (tenant_id, cutoff, _CANDIDATE_WINDOW),
    )
    candidates = cursor.fetchall()
    if not candidates:
        return 0

    now = time.monotonic()
    due = []
    for log in candidates:
        call_id = str(log.get("provider_call_id") or log.get("call_sid") or "")
        if call_id and _due_for_lookup((tenant_id, call_id), now):
            due.append((log, call_id))
    due = due[: max(1, min(int(limit), 50))]
    if not due:
        return 0

    telephony = provider or get_telephony_provider(conn, tenant_id)
    reconciled = 0
    for log, call_id in due:
        _remember_lookup((tenant_id, call_id), now)  # even a failed lookup waits out the cooldown
        try:
            details = telephony.get_call(call_id)
        except Exception as exc:
            print(
                "[Call reconciliation] provider lookup failed | "
                f"call={call_id} error={type(exc).__name__}"
            )
            continue

        hangup_cause = str((details.metadata or {}).get("hangup_cause") or "")
        status = map_plivo_status(details.status, hangup_cause)
        if status not in TERMINAL_CALL_STATUSES:
            continue

        failure_reason = hangup_cause or "Recovered terminal provider call"
        cursor.execute(
            """UPDATE call_logs SET provider_status=%s, failure_reason=%s,
               estimated_telephony_cost_usd=%s,
               provider_bill_duration_seconds=%s
               WHERE id=%s AND tenant_id=%s""",
            (
                status,
                failure_reason,
                details.cost_usd,
                details.billed_duration_seconds,
                log["id"],
                tenant_id,
            ),
        )
        conn.commit()
        call_log_service.finalize_call_log(
            conn,
            str(log.get("call_sid") or call_id),
            status,
            details.duration_seconds,
        )
        reconciled += 1
        print(
            "[Call reconciliation] recovered missed terminal callback | "
            f"call={call_id} status={status} cause={hangup_cause or 'unknown'}"
        )
    return reconciled
