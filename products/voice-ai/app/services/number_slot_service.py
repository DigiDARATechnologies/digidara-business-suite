"""Paid dedicated-number slots (Rs 299/month each) and their life cycle.

Every paid number is one row in `number_slots`:
- source 'razorpay': a monthly Razorpay subscription the customer bought online.
  The webhook keeps `status` / `paid_until` in step with Razorpay.
- source 'manual': paid to DigiDARA directly; an admin records it with
  `scripts/number_slots.py grant --tenant <id> --months <n>`, which sets
  `paid_until`. The owner is emailed REMIND_DAYS before it lapses.
- source 'legacy': numbers that existed before slots were paid (never expire).

A workspace may hold as many numbers as it has *live* slots (active and not
past `paid_until`). When a slot ends -- cancelled, payment failed, or a manual
slot not renewed -- `release_excess_numbers` returns the newest extra number
to Plivo, so DigiDARA stops paying Plivo (~Rs 200/month) for it.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

logger = logging.getLogger("digidara.number_slots")

REMIND_DAYS = 3
# A Razorpay slot whose renewal has not arrived this long after paid_until is
# treated as lapsed (Razorpay retries failed charges for a few days first).
RAZORPAY_GRACE_DAYS = 3
SLOT_DAYS_PER_MONTH = 30


def _now() -> datetime:
    return datetime.utcnow()


def live_slot_count(db: Any, tenant_id: int) -> int:
    cursor = db.cursor()
    cursor.execute(
        "SELECT COUNT(*) AS total FROM number_slots WHERE tenant_id=%s AND status='active' "
        "AND (paid_until IS NULL OR paid_until > %s)",
        (tenant_id, _now()),
    )
    return int((cursor.fetchone() or {}).get("total") or 0)


def numbers_held(db: Any, tenant_id: int) -> list[dict]:
    cursor = db.cursor()
    cursor.execute(
        "SELECT id, provisioned_number FROM plivo_compliance_applications "
        "WHERE tenant_id=%s AND provisioned_number IS NOT NULL ORDER BY id DESC",
        (tenant_id,),
    )
    return list(cursor.fetchall() or [])


def list_slots(db: Any, tenant_id: int) -> list[dict]:
    cursor = db.cursor()
    cursor.execute(
        "SELECT id, source, status, paid_until, razorpay_subscription_id, cancel_at_period_end, created_at "
        "FROM number_slots WHERE tenant_id=%s AND status IN ('pending','active') ORDER BY id",
        (tenant_id,),
    )
    return list(cursor.fetchall() or [])


# ---------------------------------------------------------------- release

def _release_in_plivo(number: str) -> None:
    from app.services import plivo_provisioning_service as provisioning

    client = provisioning._main_account_client()
    client.numbers.delete(number=number.lstrip("+"))


def release_excess_numbers(db: Any, tenant_id: int, releaser=None) -> list[str]:
    """Return the newest numbers beyond the workspace's live slots to Plivo."""
    releaser = releaser or _release_in_plivo
    held = numbers_held(db, tenant_id)
    excess = len(held) - live_slot_count(db, tenant_id)
    released: list[str] = []
    if excess <= 0:
        return released
    from app.services import tenant_credentials_service

    for row in held[:excess]:
        number = row["provisioned_number"]
        try:
            releaser(number)
        except Exception as exc:  # keep the row so the next pass retries it
            logger.error("Could not release number %s for tenant %s: %s", number, tenant_id, exc)
            continue
        cursor = db.cursor()
        cursor.execute(
            "UPDATE plivo_compliance_applications SET provisioned_number=NULL, status='released' WHERE id=%s",
            (row["id"],),
        )
        existing = tenant_credentials_service.get_credential(db, tenant_id, "plivo") or {}
        if existing.get("from_number", "").lstrip("+") == str(number).lstrip("+"):
            # Calls fall back to the shared DigiDARA number.
            tenant_credentials_service.set_credential(db, tenant_id, "plivo", {**existing, "from_number": ""})
        db.commit()
        released.append(number)
        logger.info("Released number %s for tenant %s (no paid slot left)", number, tenant_id)
    return released


# ---------------------------------------------------------------- manual slots

def grant_manual(db: Any, tenant_id: int, months: int = 1, slot_id: Optional[int] = None) -> dict:
    """Record a manual payment: extend an existing manual slot, or add a new one."""
    if months < 1:
        raise ValueError("months must be at least 1")
    cursor = db.cursor()
    row = None
    if slot_id is not None:
        cursor.execute("SELECT * FROM number_slots WHERE id=%s AND tenant_id=%s AND source='manual'", (slot_id, tenant_id))
        row = cursor.fetchone()
        if not row:
            raise ValueError(f"No manual slot {slot_id} for tenant {tenant_id}")
    base = max(_now(), row["paid_until"]) if row and row.get("paid_until") else _now()
    paid_until = base + timedelta(days=SLOT_DAYS_PER_MONTH * months)
    if row:
        cursor.execute(
            "UPDATE number_slots SET status='active', paid_until=%s, reminder_sent_at=NULL, ended_at=NULL WHERE id=%s",
            (paid_until, row["id"]),
        )
        result_id = row["id"]
    else:
        cursor.execute(
            "INSERT INTO number_slots (tenant_id, source, status, paid_until) VALUES (%s,'manual','active',%s)",
            (tenant_id, paid_until),
        )
        result_id = cursor.lastrowid
    db.commit()
    return {"slot_id": result_id, "paid_until": paid_until}


def end_slot(db: Any, slot_id: int, releaser=None) -> list[str]:
    cursor = db.cursor()
    cursor.execute("SELECT tenant_id FROM number_slots WHERE id=%s", (slot_id,))
    row = cursor.fetchone()
    if not row:
        raise ValueError(f"No slot {slot_id}")
    cursor.execute("UPDATE number_slots SET status='ended', ended_at=%s WHERE id=%s", (_now(), slot_id))
    db.commit()
    return release_excess_numbers(db, int(row["tenant_id"]), releaser=releaser)


# ---------------------------------------------------------------- Razorpay slots

def record_checkout(db: Any, tenant_id: int, razorpay_subscription_id: str) -> int:
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO number_slots (tenant_id, source, status, razorpay_subscription_id) VALUES (%s,'razorpay','pending',%s)",
        (tenant_id, razorpay_subscription_id),
    )
    db.commit()
    return int(cursor.lastrowid)


_ACTIVE = {"active"}
_ENDED = {"cancelled", "completed", "expired", "halted"}


def apply_razorpay_event(db: Any, entity: dict, releaser=None) -> Optional[str]:
    """Sync a number subscription from a Razorpay webhook entity. Returns the
    new status, or None when the subscription is not a number slot."""
    sub_id = entity.get("id")
    if not sub_id:
        return None
    cursor = db.cursor()
    cursor.execute("SELECT id, tenant_id, source, paid_until FROM number_slots WHERE razorpay_subscription_id=%s", (sub_id,))
    row = cursor.fetchone()
    if not row:
        return None
    status = entity.get("status", "")
    end = entity.get("current_end")
    paid_until = datetime.utcfromtimestamp(int(end)) if end else None
    if status == "authenticated":
        return status  # Mandate authorisation is not a paid number slot.
    if status in _ACTIVE:
        if (entity.get("notes") or {}).get("billing_mode") == "auto_renewal" and not entity.get("paid_count",0):
            return status
        if not paid_until:
            return status  # No paid cycle end: do not grant indefinite access.
        cursor.execute(
            "UPDATE number_slots SET source='razorpay', status='active', paid_until=GREATEST(COALESCE(paid_until,%s), %s), ended_at=NULL WHERE id=%s",
            (paid_until, paid_until, row["id"]),
        )
        db.commit()
        return "active"
    if status in _ENDED:
        # A cancelled scheduled renewal must not release an already paid number.
        if row.get("paid_until") and row["paid_until"] > _now():
            if status == "halted":
                return status  # Retain correlation so a resumed charge can renew it.
            cursor.execute("UPDATE number_slots SET source='manual',razorpay_subscription_id=NULL,cancel_at_period_end=FALSE WHERE id=%s", (row["id"],))
            db.commit()
            return "active"
        cursor.execute("UPDATE number_slots SET status='ended', ended_at=%s WHERE id=%s", (_now(), row["id"]))
        db.commit()
        release_excess_numbers(db, int(row["tenant_id"]), releaser=releaser)
        return "ended"
    return status or None


def mark_cancel_requested(db: Any, slot_id: int) -> None:
    cursor = db.cursor()
    cursor.execute("UPDATE number_slots SET cancel_at_period_end=1 WHERE id=%s", (slot_id,))
    db.commit()


# ---------------------------------------------------------------- daily upkeep

def _admin_emails(db: Any, tenant_id: int) -> list[str]:
    cursor = db.cursor()
    cursor.execute(
        "SELECT email FROM app_users WHERE tenant_id=%s AND role_code='admin' AND is_active=1", (tenant_id,)
    )
    return [r["email"] for r in cursor.fetchall() or [] if r.get("email")]


def _remind(db: Any, slot: dict, sender) -> bool:
    emails = _admin_emails(db, int(slot["tenant_id"]))
    if not emails:
        return False
    when = slot["paid_until"].strftime("%d %b %Y")
    text = (
        f"Your dedicated calling number add-on (Rs 299/month) is paid until {when}.\n\n"
        "Please renew with DigiDARA before then to keep your number. If it is not renewed, the number is "
        "released and your calls go out on the shared DigiDARA number."
    )
    sent = False
    for to in emails:
        try:
            sender(to, "Your DigiDARA calling number needs renewal", text)
            sent = True
        except Exception as exc:
            logger.warning("Number renewal reminder to %s failed: %s", to, exc)
    return sent


def run_daily_upkeep(db: Any, sender=None, releaser=None) -> dict:
    """Remind owners of manual slots about to lapse, end lapsed slots, and
    release numbers that no longer have a paid slot."""
    if sender is None:
        from app.services.email_service import send_email as sender
    now = _now()
    cursor = db.cursor()
    reminded = ended = 0
    cursor.execute(
        "SELECT id, tenant_id, paid_until FROM number_slots WHERE source='manual' AND status='active' "
        "AND paid_until IS NOT NULL AND paid_until > %s AND paid_until <= %s AND reminder_sent_at IS NULL",
        (now, now + timedelta(days=REMIND_DAYS)),
    )
    for slot in cursor.fetchall() or []:
        if _remind(db, slot, sender):
            db.cursor().execute("UPDATE number_slots SET reminder_sent_at=%s WHERE id=%s", (now, slot["id"]))
            db.commit()
            reminded += 1
    cursor.execute(
        "SELECT id, tenant_id FROM number_slots WHERE status='active' AND paid_until IS NOT NULL AND ("
        "(source='manual' AND paid_until <= %s) OR (source='razorpay' AND paid_until <= %s))",
        (now, now - timedelta(days=RAZORPAY_GRACE_DAYS)),
    )
    lapsed = cursor.fetchall() or []
    tenants = set()
    for slot in lapsed:
        db.cursor().execute("UPDATE number_slots SET status='ended', ended_at=%s WHERE id=%s", (now, slot["id"]))
        tenants.add(int(slot["tenant_id"]))
        ended += 1
    db.commit()
    released: list[str] = []
    for tenant_id in tenants:
        released += release_excess_numbers(db, tenant_id, releaser=releaser)
    return {"reminded": reminded, "ended": ended, "released": released}
