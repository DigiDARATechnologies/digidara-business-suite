"""Which of a tenant's own numbers a campaign uses, and for which calls.

A campaign is 'outbound' (dials from the tenant's calling number), 'inbound'
(answers calls to a number, through that number's receptionist) or 'both'.
Inbound used to be wired by hand: DigiDARA's receptionist pointed at an
outbound follow-up script ("re-contact students who enquired...") until it was
re-pointed in the database. Saving an inbound/both campaign now links the
number's receptionist itself, so every tenant sets this from the campaign form.
"""

from __future__ import annotations

from typing import Any, Optional

from app.services import receptionist_service
from app.services.plivo_provisioning_service import (
    APPROVED_COMPLIANCE_STATUSES,
    canonical_indian_number,
    get_verified_tenant_calling_credentials,
    get_shared_outbound_credentials,
)

DIRECTIONS = ("inbound", "outbound", "both")


class CampaignNumberError(ValueError):
    """A number/direction combination this tenant cannot use."""


def _display(digits: str) -> str:
    return f"+{digits}" if digits else ""


def list_tenant_numbers(db: Any, tenant_id: int) -> list[dict]:
    """The tenant's own numbers only: its verified calling number, numbers it
    bought, and numbers its receptionists answer."""
    numbers: dict[str, dict] = {}

    def add(raw: Optional[str], *, inbound: bool = False, outbound: bool = False) -> None:
        digits = canonical_indian_number(raw or "")
        if not digits:
            return
        entry = numbers.setdefault(digits, {"number": _display(digits), "inbound": False, "outbound": False})
        entry["inbound"] = entry["inbound"] or inbound
        entry["outbound"] = entry["outbound"] or outbound

    calling = get_verified_tenant_calling_credentials(db, tenant_id) or {}
    # A bought number is set up for inbound automatically (provision_number).
    add(calling.get("from_number"), inbound=True, outbound=True)
    shared = get_shared_outbound_credentials(db, tenant_id) or {}
    add(shared.get("from_number"), outbound=True)

    cursor = db.cursor()
    cursor.execute(
        "SELECT status, provisioned_number FROM plivo_compliance_applications WHERE tenant_id=%s",
        (tenant_id,),
    )
    for row in cursor.fetchall() or []:
        if str(row.get("status") or "").strip().lower() in APPROVED_COMPLIANCE_STATUSES:
            add(row.get("provisioned_number"), inbound=True)
    for receptionist in receptionist_service.list_receptionists(db, tenant_id):
        add(receptionist.get("phone_number"), inbound=True)
    return sorted(numbers.values(), key=lambda n: n["number"])


def validate_campaign_number(
    db: Any, tenant_id: int, direction: str, phone_number: Optional[str],
) -> Optional[str]:
    """Canonical '+91...' form of the chosen number, checked against the
    tenant's own numbers and the chosen direction."""
    if direction not in DIRECTIONS:
        raise CampaignNumberError("call_direction must be inbound, outbound or both")
    digits = canonical_indian_number(phone_number or "")
    if not digits:
        if direction in ("inbound", "both"):
            raise CampaignNumberError("Choose which of your numbers this campaign answers")
        return None
    available = {canonical_indian_number(n["number"]): n for n in list_tenant_numbers(db, tenant_id)}
    entry = available.get(digits)
    if entry is None:
        raise CampaignNumberError("That number is not one of this workspace's numbers")
    if direction in ("inbound", "both") and not entry["inbound"]:
        raise CampaignNumberError("This number is available for outbound calls only.")
    if direction in ("outbound", "both") and not entry["outbound"]:
        raise CampaignNumberError("That number cannot place outbound calls yet")
    return _display(digits)


def link_inbound_number(db: Any, tenant_id: int, campaign_id: int, phone_number: str) -> int:
    """Point the receptionist answering this number at the campaign, creating
    one with sensible defaults if the number has none yet. Returns its id."""
    digits = canonical_indian_number(phone_number)
    for receptionist in receptionist_service.list_receptionists(db, tenant_id):
        if canonical_indian_number(receptionist.get("phone_number") or "") == digits:
            cursor = db.cursor()
            cursor.execute(
                "UPDATE receptionists SET campaign_id=%s WHERE id=%s AND tenant_id=%s",
                (campaign_id, receptionist["id"], tenant_id),
            )
            db.commit()
            return int(receptionist["id"])
    cursor = db.cursor()
    cursor.execute("SELECT name FROM tenants WHERE id=%s", (tenant_id,))
    business = (cursor.fetchone() or {}).get("name") or "Our business"
    created = receptionist_service.create_receptionist(db, tenant_id, {
        "name": f"Inbound {_display(digits)}",
        "business_name": business,
        "phone_number": _display(digits),
        "campaign_id": campaign_id,
    })
    return int(created["id"])


def receptionists_using_campaign(db: Any, tenant_id: int, campaign_id: int) -> list[dict]:
    return [
        r for r in receptionist_service.list_receptionists(db, tenant_id)
        if int(r.get("campaign_id") or 0) == int(campaign_id)
    ]
