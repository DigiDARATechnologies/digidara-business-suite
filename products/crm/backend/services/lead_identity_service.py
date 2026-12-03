"""Tenant-safe lead identity validation.

Phone numbers are compared by digits (with the CRM's India default country
code), and email addresses are compared case-insensitively.  The stored value
can remain human friendly while duplicate detection stays consistent.
"""
import re

from extensions import db
from models import Lead, Tenant


class DuplicateLeadError(ValueError):
    """Raised when a phone number or email is already used by a tenant lead."""


def normalize_phone(value):
    digits = re.sub(r"\D+", "", str(value or ""))
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 10:
        digits = f"91{digits}"
    return digits


def normalize_email(value):
    return str(value or "").strip().casefold()


def _identity(lead):
    return normalize_phone(lead.phone), normalize_email(lead.email)


def _lock_tenant_identity_writes(tenant_id):
    """Serialize identity checks for one tenant until the transaction ends.

    Application-level duplicate checks alone can race when two imports or API
    requests arrive together. Locking the tenant row makes the later request
    wait for the earlier commit before it checks the phone again. SQLite
    safely treats ``FOR UPDATE`` as a no-op in tests; MySQL enforces the lock.
    """
    with db.session.no_autoflush:
        db.session.query(Tenant.id).filter(Tenant.id == tenant_id).with_for_update().one()


def find_lead_by_identity(tenant_id, phone=None, email=None, exclude_id=None):
    """Return the tenant lead already owning either supplied identity."""
    wanted_phone = normalize_phone(phone)
    wanted_email = normalize_email(email)
    if not wanted_phone and not wanted_email:
        return None
    _lock_tenant_identity_writes(tenant_id)
    query = Lead.query.filter(Lead.tenant_id == tenant_id)
    if exclude_id is not None:
        query = query.filter(Lead.id != exclude_id)
    phone_match = None
    email_match = None
    with db.session.no_autoflush:
        rows = query.all()
    for existing in rows:
        existing_phone, existing_email = _identity(existing)
        if wanted_phone and existing_phone == wanted_phone:
            phone_match = phone_match or existing
        if wanted_email and existing_email == wanted_email:
            email_match = email_match or existing
    if phone_match and email_match and phone_match.id != email_match.id:
        raise DuplicateLeadError(
            f"Phone number belongs to {phone_match.name} (Lead #{phone_match.id}), while email address belongs to "
            f"{email_match.name} (Lead #{email_match.id}). Review those existing leads before syncing this contact."
        )
    return phone_match or email_match


def ensure_unique_lead_identity(lead, candidates=None):
    """Reject a repeated phone or email inside one tenant.

    ``candidates`` lets CSV imports validate against already parsed rows without
    issuing a database query for every line.
    """
    phone, email = _identity(lead)
    if not phone and not email:
        return lead

    _lock_tenant_identity_writes(lead.tenant_id)

    if candidates is None:
        candidates = Lead.query.filter(Lead.tenant_id == lead.tenant_id)
        if lead.id is not None:
            candidates = candidates.filter(Lead.id != lead.id)
        with db.session.no_autoflush:
            candidates = candidates.all()

    phone_match = None
    email_match = None
    for existing in candidates:
        if existing is lead or existing.tenant_id != lead.tenant_id:
            continue
        if lead.id is not None and existing.id == lead.id:
            continue
        existing_phone, existing_email = _identity(existing)
        if phone and existing_phone == phone and phone_match is None:
            phone_match = existing
        if email and existing_email == email and email_match is None:
            email_match = existing
        if phone_match and (not email or email_match):
            break

    conflicts = []
    if phone_match:
        conflicts.append(("Phone number", phone_match))
    if email_match:
        conflicts.append(("Email address", email_match))
    if not conflicts:
        return lead

    details = []
    for label, existing in conflicts:
        reference = f"Lead #{existing.id}" if existing.id is not None else "another row in this import"
        name = str(existing.name or "Existing lead").strip()
        details.append(f"{label} is already used by {name} ({reference})")
    raise DuplicateLeadError(". ".join(details) + ". Open the existing lead instead of creating a duplicate.")
