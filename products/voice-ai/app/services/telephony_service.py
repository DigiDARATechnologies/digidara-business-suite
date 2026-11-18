"""Provider-neutral outbound calling and campaign queue orchestration."""

from __future__ import annotations

from functools import partial
import hashlib
import os
import json
import re
import time
import uuid
from typing import Optional
from urllib.parse import urlencode

from dotenv import load_dotenv

from app.services import call_log_service
from app.services import suppression_service
from app.services import entitlement_service
from app.services import realtime_prewarm
from app.services import plivo_provisioning_service
from app.services.call_guardrail_service import call_duration_limit_seconds
from app.services.telephony import get_telephony_provider


def _reload_env() -> None:
    load_dotenv(
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env")),
        override=True,
    )


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", (phone or "").strip())
    if not digits:
        raise ValueError("Phone number is empty")
    # Legacy customer records may retain India's domestic trunk prefix.
    # Plivo needs E.164, so 09384283226 must dial as +919384283226.
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        return f"+91{digits}"
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    return f"+{digits}"


def _public_base_url() -> str:
    return (os.getenv("WEBHOOK_BASE_URL") or "").strip().rstrip("/")


def is_suppressed(
    db, customer_id: int, tenant_id: int,
    phone_number: Optional[str] = None,
) -> bool:
    """Return True if this customer must not be dialed.

    Checks both the per-customer do_not_call flag and the org-wide
    suppression_list (phone-hash), since duplicate customer records for the
    same real phone number are possible and either could carry the opt-out.
    """
    cursor = db.cursor()
    cursor.execute(
        "SELECT do_not_call,is_active,tenant_id,phone FROM customers "
        "WHERE id=%s AND tenant_id=%s",
        (customer_id, tenant_id),
    )
    customer = cursor.fetchone() or {}
    if customer.get("do_not_call"):
        return True

    raw_phone = phone_number or customer.get("phone") or ""
    if not re.sub(r"\D+", "", str(raw_phone)):
        return False
    if not customer or not customer.get("tenant_id"):
        return True
    org_id = int(customer["tenant_id"])
    # BUG-011: match the number, not its spelling -- see suppression_service.
    phone_hashes = suppression_service.suppression_hashes(raw_phone)
    placeholders = ",".join(["%s"] * len(phone_hashes))
    cursor.execute(
        f"SELECT 1 FROM suppression_list WHERE tenant_id=%s AND phone_hash IN ({placeholders}) LIMIT 1",
        (org_id, *phone_hashes),
    )
    return cursor.fetchone() is not None


def has_owned_call_context(
    db, customer_id: int, campaign_id: int, tenant_id: int,
) -> bool:
    """Require both call parents to belong to the authenticated tenant."""
    cursor = db.cursor()
    cursor.execute(
        """SELECT 1 FROM customers c
           JOIN campaigns p ON p.id=%s AND p.tenant_id=%s
           WHERE c.id=%s AND c.tenant_id=%s LIMIT 1""",
        (campaign_id, tenant_id, customer_id, tenant_id),
    )
    return cursor.fetchone() is not None


def has_verified_tenant_calling_number(db, tenant_id: int) -> bool:
    """Whether this tenant owns a verified number or has an explicit outbound grant.

    This deliberately does not consult the shared Plivo environment fallback.
    """
    return (plivo_provisioning_service.get_verified_tenant_calling_credentials(db, tenant_id)
            or plivo_provisioning_service.get_shared_outbound_credentials(db, tenant_id)) is not None


def calling_number_setup_required_result() -> dict:
    """A consistent, non-error result for every outbound-call entry point."""
    return {
        "message": "Set up and verify a dedicated calling number before placing outbound calls.",
        "provider": "plivo",
        "provider_call_id": None,
        "request_id": None,
        "call_sid": None,
        "status": "number_setup_required",
        "setup_path": "/integrations/plivo-number",
    }


def start_outbound_call(
    db,
    tenant_id: int,
    customer_id: int,
    phone_number: str,
    campaign_id: int,
    sheet_url: Optional[str] = None,
    sheet_row: Optional[int] = None,
) -> dict:
    _reload_env()

    if not has_owned_call_context(
        db, customer_id, campaign_id, tenant_id
    ):
        return {
            "message": "Customer or campaign is unavailable for this tenant.",
            "provider": "plivo",
            "provider_call_id": None,
            "request_id": None,
            "call_sid": None,
            "status": "invalid_context",
        }

    # An inbound-only campaign answers a number; it must never dial out.
    direction_cursor = db.cursor()
    direction_cursor.execute(
        "SELECT call_direction FROM campaigns WHERE id=%s AND tenant_id=%s",
        (campaign_id, tenant_id),
    )
    if str((direction_cursor.fetchone() or {}).get("call_direction") or "outbound") == "inbound":
        return {
            "message": "This campaign is for inbound calls only; choose an outbound campaign.",
            "provider": "plivo",
            "provider_call_id": None,
            "request_id": None,
            "call_sid": None,
            "status": "inbound_only_campaign",
        }

    # Never instantiate a provider without an approved owned number or an
    # explicit operator-managed outbound grant.  get_telephony_provider has a legacy shared-env fallback;
    # using it here would let a new workspace spend against DigiDARA's account.
    if not has_verified_tenant_calling_number(db, tenant_id):
        return calling_number_setup_required_result()

    provider = get_telephony_provider(db, tenant_id)
    base_url = _public_base_url()
    duration_limit = call_duration_limit_seconds()

    if is_suppressed(db, customer_id, tenant_id, phone_number):
        return {
            "message": "Customer is on the do-not-call list; call not placed.",
            "provider": provider.name,
            "provider_call_id": None,
            "request_id": None,
            "call_sid": None,
            "status": "suppressed",
        }

    quota_block = entitlement_service.check_call_quota(db, tenant_id)
    if quota_block == "approval_pending":
        return {
            "message": "Your workspace is awaiting approval from DigiDARA before it can place calls. We will contact you shortly.",
            "provider": provider.name,
            "provider_call_id": None,
            "request_id": None,
            "call_sid": None,
            "status": "approval_pending",
        }
    if quota_block == "subscription_inactive":
        return {
            "message": "This workspace's subscription is not active; call not placed.",
            "provider": provider.name,
            "provider_call_id": None,
            "request_id": None,
            "call_sid": None,
            "status": "subscription_inactive",
        }
    if quota_block == "quota_exceeded":
        return {
            "message": "You've used all your AI call minutes for this month, so this call was not placed. Buy extra minutes or upgrade your plan in Usage & Billing to keep calling.",
            "provider": provider.name,
            "provider_call_id": None,
            "request_id": None,
            "call_sid": None,
            "status": "quota_exceeded",
        }

    existing = call_log_service.find_active_call(
        db, customer_id, campaign_id, tenant_id
    )
    if existing:
        return {
            "message": "An active call already exists for this lead and campaign.",
            "provider": existing.get("provider") or "plivo",
            "provider_call_id": existing.get("provider_call_id"),
            "request_id": existing.get("provider_request_id"),
            "call_sid": existing.get("provider_call_id") or existing.get("call_sid"),
            "status": existing.get("call_status") or existing.get("status"),
            "log": existing,
        }

    correlation_id = uuid.uuid4().hex
    if not provider.is_configured() or not base_url or "your-" in base_url:
        request_id = f"sim_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        log = call_log_service.create_call_log(
            db, tenant_id, customer_id, campaign_id, request_id, "simulated",
            sheet_url, sheet_row, provider=provider.name,
            provider_request_id=request_id, correlation_id=correlation_id,
            provider_metadata={"time_limit_seconds": duration_limit},
        )
        return {
            "message": (
                "Simulation mode — configure Plivo credentials and a public HTTPS/WSS "
                "WEBHOOK_BASE_URL to place a real call."
            ),
            "provider": provider.name,
            "provider_call_id": None,
            "request_id": request_id,
            "call_sid": request_id,
            "status": "simulated",
            "log": log,
        }

    query = urlencode({
        "customer_id": customer_id,
        "campaign_id": campaign_id,
        "correlation_id": correlation_id,
    })
    provisional_id = f"pending_{correlation_id}"
    log = call_log_service.create_call_log(
        db, tenant_id, customer_id, campaign_id, provisional_id, "queued",
        sheet_url, sheet_row, provider=provider.name,
        correlation_id=correlation_id,
    )
    # Start opening the OpenAI Realtime connection now, before the phone
    # even starts ringing, so its ~2s connect+session-setup cost overlaps
    # with Plivo's own ring/answer time instead of running serially after
    # the customer picks up (see realtime_prewarm.py). Best-effort: never
    # blocks or fails this call if it doesn't work out.
    realtime_prewarm.prewarm(correlation_id, tenant_id, customer_id, campaign_id, db)
    try:
        result = provider.create_call(
            to=normalize_phone(phone_number),
            answer_url=f"{base_url}/api/plivo/answer?{query}",
            ring_url=f"{base_url}/api/plivo/ring?{query}",
            hangup_url=f"{base_url}/api/plivo/hangup?{query}",
            fallback_url=f"{base_url}/api/plivo/fallback?{query}",
            time_limit_seconds=duration_limit,
        )
        cursor = db.cursor()
        cursor.execute(
            """UPDATE call_logs SET call_sid=%s,provider=%s,provider_request_id=%s,
               status='initiated',call_status='initiated',provider_status='initiated',
               provider_metadata=%s,started_at=COALESCE(started_at,NOW())
               WHERE id=%s""",
            (
                result.request_id, result.provider, result.request_id,
                json.dumps(
                    {**dict(result.metadata), "time_limit_seconds": duration_limit},
                    ensure_ascii=False,
                ),
                log["id"],
            ),
        )
        db.commit()
        log = call_log_service.get_call_log_by_id(
            db, log["id"], tenant_id
        )
        return {
            "message": "Call initiated successfully",
            "provider": result.provider,
            "provider_call_id": result.call_id,
            "request_id": result.request_id,
            "call_sid": result.call_id or result.request_id,
            "status": "initiated",
            "log": log,
        }
    except Exception as exc:
        safe_reason = f"Plivo call creation failed ({type(exc).__name__})"
        cursor = db.cursor()
        cursor.execute(
            """UPDATE call_logs SET status='failed',call_status='failed',
               provider_status='failed',failure_reason=%s,completed_at=NOW()
               WHERE id=%s""",
            (safe_reason, log["id"]),
        )
        db.commit()
        return {
            "message": safe_reason,
            "provider": provider.name,
            "provider_call_id": None,
            "request_id": provisional_id,
            "call_sid": provisional_id,
            "status": "failed",
        }


# Statuses the app itself writes into a bulk-calling row once it has handled
# it. Any other value -- empty, pending, queued, no-answer (retried), or a
# label the user keeps in their own Status column such as "Warm Lead" -- means
# the row is still to be called. 2026-10-06: a sheet whose Status column held
# "Warm Lead"/"Cold Lead" placed no calls at all and showed no error, because
# only empty/pending/queued/no-answer used to count as callable.
HANDLED_ROW_STATUSES = frozenset({
    "calling", "ongoing", "initiated", "ringing", "in-progress", "in progress",
    "completed", "failed", "busy", "canceled", "cancelled",
    "do_not_call", "do not call",
})


def is_callable_row_status(status: str | None) -> bool:
    """Whether a bulk-calling row with this Status should still be called."""
    return (status or "").strip().lower() not in HANDLED_ROW_STATUSES


MAX_BULK_CALL_ATTEMPTS = 3


def bulk_attempt_limit_reached(db, tenant_id: int, sheet_url: str, customer_id: int) -> bool:
    """Three total attempts per customer/source batch, including the first call.

    Count persisted calls rather than row labels, so resetting a queued row or
    restarting a batch cannot reset its retry budget. Other tenants and uploads
    have independent budgets. Manual calls without a batch are unaffected.
    """
    cursor = db.cursor()
    cursor.execute(
        """SELECT COUNT(*) AS attempts FROM call_logs
           WHERE tenant_id=%s AND sheet_url=%s AND customer_id=%s""",
        (tenant_id, sheet_url, customer_id),
    )
    return int(cursor.fetchone()["attempts"]) >= MAX_BULK_CALL_ATTEMPTS


def trigger_next_queued_call(
    sheet_url: str, campaign_id: int, tenant_id: int,
) -> None:
    from app.database.db import get_db_connection
    from app.services import bulk_upload_service, customer_service, google_sheets_service

    is_upload = bulk_upload_service.is_upload_reference(sheet_url)
    if is_upload:
        read_rows = partial(bulk_upload_service.read_rows, tenant_id=tenant_id)
        write_status = partial(bulk_upload_service.update_status, tenant_id=tenant_id)
    else:
        read_rows = partial(google_sheets_service.read_sheet_data, tenant_id=tenant_id)
        write_status = partial(google_sheets_service.update_sheet_status, tenant_id=tenant_id)

    db = get_db_connection()
    try:
        for index, row in enumerate(read_rows(sheet_url) or []):
            status = (row.get("Status") or row.get("status") or "").strip().lower()
            if not is_callable_row_status(status):
                continue
            row_index = row.get("row_number") or (index + 2)
            phone = row.get("Phone") or row.get("phone") or ""
            if not phone:
                continue
            customer_id = customer_service.upsert_customer(
                db,
                tenant_id=tenant_id,
                name=row.get("Name") or row.get("name") or "",
                phone=phone,
                language=(row.get("Language") or row.get("language") or "english").lower(),
                investigated_course=row.get("Investigated Course") or row.get("investigated_course") or "",
                internship_or_course=row.get("Internship or Course") or row.get("internship_or_course") or "",
                course_duration=row.get("Course Duration") or row.get("course_duration") or "",
                sheet_url=sheet_url,
                sheet_row=row_index,
            )
            if is_suppressed(db, customer_id, tenant_id, phone):
                write_status(sheet_url, row_index, "do_not_call")
                continue
            if bulk_attempt_limit_reached(db, tenant_id, sheet_url, customer_id):
                write_status(sheet_url, row_index, "no-answer")
                continue
            if is_upload:
                # The operator may have pressed Stop after the rows were read.
                if not bulk_upload_service.claim_row_for_calling(sheet_url, row_index, tenant_id=tenant_id):
                    continue
            else:
                write_status(sheet_url, row_index, "calling")
            start_outbound_call(
                db, tenant_id, customer_id, phone, campaign_id,
                sheet_url, row_index,
            )
            break
    finally:
        db.close()
