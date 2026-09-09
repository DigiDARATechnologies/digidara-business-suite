"""Tenant-scoped inbound receptionist configuration and DID routing."""

from __future__ import annotations

import json
import re
from typing import Any


def normalize_phone(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def get_receptionist_by_number(db: Any, receiving_number: str | None) -> dict | None:
    """Resolve an enabled receptionist by the Plivo ``To`` DID.

    Numbers are normalized before comparison so provider formatting cannot
    accidentally route a caller to a different tenant.
    """
    did = normalize_phone(receiving_number)
    if not did:
        return None
    cursor = db.cursor()
    cursor.execute(
        """SELECT r.*, c.id AS campaign_id, c.tenant_id AS campaign_tenant_id
           FROM receptionists r
           JOIN campaigns c ON c.id=r.campaign_id AND c.tenant_id=r.tenant_id
           WHERE r.phone_number_normalized=%s AND r.enabled=TRUE
             AND c.status='active'
           LIMIT 1""",
        (did,),
    )
    return cursor.fetchone()


def get_receptionist(db: Any, receptionist_id: int, tenant_id: int) -> dict | None:
    cursor = db.cursor()
    cursor.execute(
        "SELECT * FROM receptionists WHERE id=%s AND tenant_id=%s",
        (receptionist_id, tenant_id),
    )
    return cursor.fetchone()


def list_receptionists(db: Any, tenant_id: int) -> list[dict]:
    cursor = db.cursor()
    cursor.execute(
        "SELECT * FROM receptionists WHERE tenant_id=%s ORDER BY id DESC", (tenant_id,)
    )
    return cursor.fetchall()


def create_receptionist(db: Any, tenant_id: int, data: dict) -> dict:
    phone = normalize_phone(data["phone_number"])
    if not phone:
        raise ValueError("A valid receiving phone number is required")
    cursor = db.cursor()
    cursor.execute("SELECT id FROM campaigns WHERE id=%s AND tenant_id=%s", (data["campaign_id"], tenant_id))
    if not cursor.fetchone():
        raise ValueError("Campaign is not available in this workspace")
    cursor.execute(
        """INSERT INTO receptionists
           (tenant_id,name,enabled,business_name,phone_number,phone_number_normalized,
            greeting,default_language,allowed_languages,scenario,campaign_id,
            callback_enabled,appointment_enabled,human_handoff_enabled,
            human_transfer_number,business_hours,after_hours_message,fallback_message)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (tenant_id, data["name"], data.get("enabled", True), data["business_name"],
         data["phone_number"], phone, data.get("greeting"), data.get("default_language", "english"),
         json.dumps(data.get("allowed_languages", ["english", "tamil"])), data.get("scenario", "general_msme"),
         data["campaign_id"], data.get("callback_enabled", True), data.get("appointment_enabled", False),
         data.get("human_handoff_enabled", False), data.get("human_transfer_number"),
         data.get("business_hours"), data.get("after_hours_message"), data.get("fallback_message")),
    )
    db.commit()
    return get_receptionist(db, cursor.lastrowid, tenant_id) or {}


def update_receptionist(db: Any, receptionist_id: int, tenant_id: int, data: dict) -> dict | None:
    current = get_receptionist(db, receptionist_id, tenant_id)
    if not current:
        return None
    merged = {**current, **{k: v for k, v in data.items() if v is not None}}
    phone = normalize_phone(merged["phone_number"])
    cursor = db.cursor()
    cursor.execute("SELECT id FROM campaigns WHERE id=%s AND tenant_id=%s", (merged["campaign_id"], tenant_id))
    if not cursor.fetchone():
        raise ValueError("Campaign is not available in this workspace")
    cursor.execute(
        """UPDATE receptionists SET name=%s,enabled=%s,business_name=%s,phone_number=%s,
           phone_number_normalized=%s,greeting=%s,default_language=%s,allowed_languages=%s,
           scenario=%s,campaign_id=%s,callback_enabled=%s,appointment_enabled=%s,
           human_handoff_enabled=%s,human_transfer_number=%s,business_hours=%s,
           after_hours_message=%s,fallback_message=%s WHERE id=%s AND tenant_id=%s""",
        (merged["name"], merged["enabled"], merged["business_name"], merged["phone_number"], phone,
         merged.get("greeting"), merged.get("default_language", "english"),
         json.dumps(merged.get("allowed_languages") if isinstance(merged.get("allowed_languages"), list) else json.loads(merged.get("allowed_languages") or "[]")),
         merged.get("scenario", "general_msme"), merged["campaign_id"], merged.get("callback_enabled", True),
         merged.get("appointment_enabled", False), merged.get("human_handoff_enabled", False),
         merged.get("human_transfer_number"), merged.get("business_hours"), merged.get("after_hours_message"),
         merged.get("fallback_message"), receptionist_id, tenant_id),
    )
    db.commit()
    return get_receptionist(db, receptionist_id, tenant_id)
