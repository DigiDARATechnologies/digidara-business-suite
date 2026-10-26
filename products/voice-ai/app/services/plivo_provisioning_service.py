"""Automated Plivo India number provisioning.

The flow: an tenant submits its business KYC documents through our own
UI; this module submits them to Plivo's Compliance API on DigiDARA's main
account. Once Plivo approves the application (delivered via webhook), the
tenant picks a specific number from a trust-tier prefix (080/022 today;
160 pending confirmation with Plivo — see TECHNICAL_DEBT.md), we buy that
exact number under the approved application, create an isolated Plivo
subaccount for the tenant if it doesn't have one yet, and move the
number into it. The subaccount's resulting Auth ID/Token are stored through
the existing tenant_credentials_service, so the tenant's calls resolve
to their own dedicated Plivo identity with no further manual setup.

DigiDARA's own main account credentials (PLIVO_AUTH_ID/PLIVO_AUTH_TOKEN) are
used for every call in this module — a tenant has no Plivo account of its own
until this flow completes, so there is nothing tenant-specific to resolve
credentials from yet.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any, Optional

import plivo

from app.services import tenant_credentials_service

# STD-code prefixes chosen for caller recognizability/answer-rate, not
# geography. 160 is a known TRAI-mandated business-caller series but is
# intentionally left out until its exact Search API parameters are confirmed
# with Plivo directly.
PREFIX_CITY_MAP = {
    "080": "Bangalore",
    "022": "Mumbai",
}


class ProvisioningError(Exception):
    """A Plivo provisioning step failed in a way the caller should see."""


class PurchasePolicyError(ProvisioningError):
    """The purchase was refused by our own rules BEFORE anything was bought
    (bad number, disallowed prefix, or a compliance application that is not this
    workspace's, not approved, or already used) -- a client error, not a Plivo failure."""


# A compliance application must be approved by Plivo before it can back a number.
APPROVED_COMPLIANCE_STATUSES = {"accepted", "approved"}


def get_verified_tenant_calling_credentials(db, tenant_id: int) -> Optional[dict[str, str]]:
    """Return credentials only for a completed, tenant-owned number setup.

    The generic credential resolver deliberately retains a shared-environment
    fallback for legacy/inbound integrations.  Outbound calls must never use
    that fallback: the caller ID and subaccount must both be tied to an
    approved compliance application belonging to this tenant.
    """
    credentials = tenant_credentials_service.get_credential(db, tenant_id, "plivo") or {}
    required = ("auth_id", "auth_token", "from_number")
    if not all(str(credentials.get(field) or "").strip() for field in required):
        return None

    credential_number = canonical_indian_number(credentials["from_number"])
    cursor = db.cursor()
    cursor.execute(
        """SELECT status, provisioned_number, subaccount_auth_id
           FROM plivo_compliance_applications WHERE tenant_id=%s""",
        (tenant_id,),
    )
    for application in cursor.fetchall() or []:
        if str(application.get("status") or "").strip().lower() not in APPROVED_COMPLIANCE_STATUSES:
            continue
        if str(application.get("subaccount_auth_id") or "").strip() != credentials["auth_id"].strip():
            continue
        if canonical_indian_number(application.get("provisioned_number") or "") == credential_number:
            return {field: credentials[field].strip() for field in required}
    return None


def get_shared_outbound_credentials(db, tenant_id: int) -> Optional[dict[str, str]]:
    """Operator-only grants: target:owner IDs, never a general env fallback.

    Resolve the owner's currently verified number without copying credentials or
    compliance ownership. Grants cannot chain and do not grant inbound routing.
    """
    grants = {}
    for entry in os.getenv("PLIVO_SHARED_OUTBOUND_GRANTS", "").split(","):
        parts = entry.strip().split(":")
        if len(parts) == 2 and all(part.isdigit() for part in parts):
            target, owner = map(int, parts)
            if target > 0 and owner > 0 and target != owner:
                grants[target] = owner
    owner = grants.get(int(tenant_id))
    if owner is None:
        return None
    if get_verified_tenant_calling_credentials(db, tenant_id):
        return None
    cursor = db.cursor()
    cursor.execute("SELECT id FROM tenants WHERE id IN (%s,%s) AND status=%s",
                   (tenant_id, owner, "active"))
    if {row["id"] for row in cursor.fetchall() or []} != {int(tenant_id), owner}:
        return None
    return get_verified_tenant_calling_credentials(db, owner)


def canonical_indian_number(number: str) -> str:
    """Digits with the 91 country code: 918031452648 / +91 80 3145 2648 / 08031452648."""
    digits = "".join(ch for ch in str(number or "") if ch.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        digits = "91" + digits
    return digits


def validate_number_policy(number: str) -> str:
    """Only numbers in the supported STD series (PREFIX_CITY_MAP: 080 / 022) may be
    bought. Returns the canonical digits, or raises PurchasePolicyError."""
    digits = canonical_indian_number(number)
    allowed = tuple("91" + prefix.lstrip("0") for prefix in PREFIX_CITY_MAP)
    if len(digits) != 12 or not digits.startswith(allowed):
        raise PurchasePolicyError(
            f"Only Indian numbers in the {', '.join(sorted(PREFIX_CITY_MAP))} series can be provisioned; "
            f"{number!r} is not one of them"
        )
    return digits


def _check_compliance_application(db, tenant_id: int, application_id: str, number_digits: str) -> None:
    """The application must belong to THIS workspace, be approved by Plivo and not
    already back another number (it used to be any string the client sent)."""
    cursor = db.cursor()
    cursor.execute(
        """SELECT status, provisioned_number FROM plivo_compliance_applications
           WHERE tenant_id=%s AND plivo_compliance_id=%s""",
        (tenant_id, str(application_id or "").strip()),
    )
    application = cursor.fetchone()
    if not application:
        raise PurchasePolicyError("Unknown compliance application for this workspace")
    if str(application.get("status") or "").strip().lower() not in APPROVED_COMPLIANCE_STATUSES:
        raise PurchasePolicyError(
            f"Compliance application is not approved yet (status: {application.get('status') or 'unknown'})"
        )
    used_for = application.get("provisioned_number")
    if used_for and canonical_indian_number(used_for) != number_digits:
        raise PurchasePolicyError("This compliance application already backs another number")


def _main_account_client() -> plivo.RestClient:
    auth_id = (os.getenv("PLIVO_AUTH_ID") or "").strip()
    auth_token = (os.getenv("PLIVO_AUTH_TOKEN") or "").strip()
    if not auth_id or not auth_token:
        raise ProvisioningError("PLIVO_AUTH_ID/PLIVO_AUTH_TOKEN are not configured")
    return plivo.RestClient(auth_id=auth_id, auth_token=auth_token)


def _as_dict(response: Any) -> dict:
    """Plivo SDK responses are attribute-access objects, not plain dicts."""
    try:
        return dict(vars(response))
    except TypeError:
        return {"value": response}


def get_compliance_requirements(country_iso: str = "IN", number_type: str = "local") -> dict:
    """Return the document types/fields Plivo requires for this country/number type."""
    client = _main_account_client()
    response = client.phone_number_compliance_requirements.get(
        country_iso=country_iso, number_type=number_type, user_type="business",
    )
    return _as_dict(response)


def submit_compliance_application(
    db, tenant_id: int, *,
    business_name: str, business_email: str, address_line1: str, city: str,
    state: str, postal_code: str, registration_number: str,
    document_type_ids: list[str], document_paths: list[str], callback_url: str,
    country_iso: str = "IN", number_type: str = "local",
) -> dict:
    """Submit a customer's KYC documents to Plivo on their behalf and record the application."""
    if len(document_type_ids) != len(document_paths):
        raise ValueError("document_type_ids and document_paths must be the same length")
    client = _main_account_client()
    documents = [
        {"document_type_id": doc_type_id, "data_fields": {"business_name": business_name}}
        for doc_type_id in document_type_ids
    ]
    data = {
        "country_iso": country_iso,
        "number_type": number_type,
        "alias": f"org-{tenant_id}-compliance",
        "end_user": {
            "type": "business",
            "name": business_name,
            "email": business_email,
            "address_line1": address_line1,
            "city": city,
            "state": state,
            "postal_code": postal_code,
            "country": country_iso,
            "registration_number": registration_number,
        },
        "documents": documents,
        "callback_url": callback_url,
        "callback_method": "POST",
    }
    try:
        response = client.phone_number_compliance.create(data=data, documents=document_paths)
    except Exception as exc:
        raise ProvisioningError(f"Plivo rejected the compliance application: {exc}") from exc

    payload = _as_dict(response)
    compliance_id = payload.get("compliance_id") or payload.get("id")

    cursor = db.cursor()
    cursor.execute(
        """INSERT INTO plivo_compliance_applications
               (tenant_id, plivo_compliance_id, status, country_iso, number_type,
                business_name, business_email, raw_response)
           VALUES (%s,%s,'pending',%s,%s,%s,%s,%s)""",
        (
            tenant_id, compliance_id, country_iso, number_type,
            business_name, business_email, json.dumps(payload, default=str),
        ),
    )
    db.commit()
    return payload


def _callback_secret() -> str:
    for name in ("PLIVO_COMPLIANCE_WEBHOOK_SECRET", "PLIVO_STREAM_TOKEN_SECRET", "JWT_SECRET"):
        value = (os.getenv(name) or "").strip()
        if len(value) >= 16:
            return value
    return ""


def compliance_callback_token(tenant_id: int) -> str:
    """Per-tenant capability token embedded in the callback URL given to Plivo.

    BUG-006: Plivo's Compliance API has no documented callback signature, so the
    endpoint accepted any POST shaped like a callback and let an anonymous caller
    mark any tenant's application approved/rejected. The URL we hand Plivo at
    submission now carries HMAC(server secret, tenant), which only we and Plivo
    (from our own request) ever see; the webhook rejects anything without it."""
    secret = _callback_secret()
    if not secret:
        raise ProvisioningError(
            "No webhook signing secret is configured (set PLIVO_COMPLIANCE_WEBHOOK_SECRET); "
            "the compliance callback cannot be protected"
        )
    return hmac.new(
        secret.encode("utf-8"), f"plivo-compliance-callback:{int(tenant_id)}".encode("utf-8"), hashlib.sha256,
    ).hexdigest()


def verify_compliance_callback(tenant_id, token) -> bool:
    """Constant-time check; fails closed when the tenant or the secret is missing."""
    try:
        expected = compliance_callback_token(int(tenant_id))
    except (ProvisioningError, TypeError, ValueError):
        return False
    return hmac.compare_digest(expected, str(token or ""))


def handle_compliance_webhook(db, payload: dict, tenant_id: Optional[int] = None) -> Optional[dict]:
    """Update our stored application's status from Plivo's compliance callback.

    With `tenant_id` (the authenticated callback path) only that tenant's
    application can be touched, so one tenant's token can never move another
    tenant's application."""
    compliance_id = payload.get("compliance_id") or payload.get("id")
    status_value = (payload.get("status") or "").strip().lower()
    if not compliance_id or not status_value:
        return None
    scope_sql, scope_params = ("", ())
    if tenant_id is not None:
        scope_sql, scope_params = (" AND tenant_id=%s", (int(tenant_id),))
    cursor = db.cursor()
    cursor.execute(
        f"""UPDATE plivo_compliance_applications
           SET status=%s, raw_response=%s
           WHERE plivo_compliance_id=%s{scope_sql}""",
        (status_value, json.dumps(payload, default=str), compliance_id, *scope_params),
    )
    db.commit()
    cursor.execute(
        f"SELECT * FROM plivo_compliance_applications WHERE plivo_compliance_id=%s{scope_sql}",
        (compliance_id, *scope_params),
    )
    return cursor.fetchone()


def get_latest_application(db, tenant_id: int) -> Optional[dict]:
    cursor = db.cursor()
    cursor.execute(
        """SELECT * FROM plivo_compliance_applications
           WHERE tenant_id=%s ORDER BY id DESC LIMIT 1""",
        (tenant_id,),
    )
    return cursor.fetchone()


def search_numbers(prefix: str, limit: int = 10) -> list[dict]:
    """Search available India numbers for a trust-tier prefix (080/022 today)."""
    city = PREFIX_CITY_MAP.get(prefix)
    if not city:
        raise ProvisioningError(
            f"Unsupported number prefix {prefix!r}; supported: {sorted(PREFIX_CITY_MAP)}"
        )
    client = _main_account_client()
    results = client.numbers.search(country_iso="IN", type="fixed", city=city, limit=limit)
    return [
        {
            "number": n.number,
            "city": getattr(n, "city", None),
            "region": getattr(n, "region", None),
            "monthly_rental_rate": getattr(n, "monthly_rental_rate", None),
            "voice_rate": getattr(n, "voice_rate", None),
        }
        for n in results
    ]


def _ensure_subaccount(db, tenant_id: int) -> dict:
    """Return this org's Plivo subaccount, creating one if it doesn't exist yet."""
    existing = tenant_credentials_service.get_credential(db, tenant_id, "plivo")
    if existing and existing.get("auth_id") and existing.get("auth_token"):
        return existing

    client = _main_account_client()
    try:
        response = client.subaccounts.create(name=f"digidara-org-{tenant_id}", enabled=True)
    except Exception as exc:
        raise ProvisioningError(f"Could not create a Plivo subaccount: {exc}") from exc
    payload = _as_dict(response)
    subaccount_auth_id = payload.get("auth_id")
    subaccount_auth_token = payload.get("auth_token")
    if not subaccount_auth_id or not subaccount_auth_token:
        raise ProvisioningError("Plivo did not return subaccount credentials")

    credentials = {"auth_id": subaccount_auth_id, "auth_token": subaccount_auth_token}
    tenant_credentials_service.set_credential(db, tenant_id, "plivo", credentials)
    return credentials


def sync_inbound_webhook_urls() -> Optional[dict]:
    """Keep the main-account Plivo Application's answer/fallback/hangup URLs
    pointed at the current WEBHOOK_BASE_URL.

    Plivo stores these URLs on its own Application resource, set once when
    the number/application was first configured -- a changed WEBHOOK_BASE_URL
    (e.g. a Cloudflare Quick Tunnel hostname, which changes every restart)
    never reaches Plivo on its own just because .env changed. Without this,
    inbound calls silently fail against a dead hostname even though .env and
    the running backend are both correct (found and fixed by hand 2026-09-11,
    see TECHNICAL_DEBT.md "Ephemeral development ingress").

    A no-op, returning None, if Plivo credentials, PLIVO_FROM_NUMBER, or
    WEBHOOK_BASE_URL aren't all configured -- callers should treat that as
    "nothing to sync", not an error. Only calls Plivo's update API when the
    URLs are actually out of sync.
    """
    from_number = (os.getenv("PLIVO_FROM_NUMBER") or "").strip().lstrip("+")
    base = (os.getenv("WEBHOOK_BASE_URL") or "").strip().rstrip("/")
    if not (from_number and base):
        return None
    try:
        client = _main_account_client()
    except ProvisioningError:
        return None

    number = client.numbers.get(from_number)
    application_uri = getattr(number, "application", None) or ""
    app_id = application_uri.rstrip("/").rsplit("/", 1)[-1]
    if not app_id:
        return None

    application = client.applications.get(app_id)
    desired = {
        "answer_url": f"{base}/api/plivo/inbound",
        "fallback_answer_url": f"{base}/api/plivo/fallback",
        "hangup_url": f"{base}/api/plivo/hangup",
    }
    current = {key: getattr(application, key, None) for key in desired}
    if current == desired:
        return {"app_id": app_id, "changed": False}

    client.applications.update(
        app_id,
        answer_url=desired["answer_url"], answer_method="POST",
        fallback_answer_url=desired["fallback_answer_url"], fallback_method="POST",
        hangup_url=desired["hangup_url"], hangup_method="POST",
    )
    return {"app_id": app_id, "changed": True, **desired}


def _inbound_urls() -> Optional[dict]:
    base = (os.getenv("WEBHOOK_BASE_URL") or "").strip().rstrip("/")
    if not base:
        return None
    return {
        "answer_url": f"{base}/api/plivo/inbound",
        "fallback_answer_url": f"{base}/api/plivo/fallback",
        "hangup_url": f"{base}/api/plivo/hangup",
    }


def ensure_tenant_inbound_application(db, tenant_id: int) -> Optional[dict]:
    """Make the tenant's own number answer inbound calls, with no manual Plivo step.

    A number bought through provision_number() lives in the tenant's
    subaccount, which Plivo signs callbacks for with the subaccount's token.
    It needs an Application in that same subaccount pointing at our inbound
    URLs (call 229 era: the number was bought and moved, but never attached
    to any Application, so inbound calls could not reach us). Idempotent:
    creates the Application once, then only updates it when the URLs drift.
    Returns None when the tenant has no own number/credentials yet.
    """
    credentials = tenant_credentials_service.get_credential(db, tenant_id, "plivo") or {}
    auth_id = str(credentials.get("auth_id") or "").strip()
    auth_token = str(credentials.get("auth_token") or "").strip()
    number = canonical_indian_number(credentials.get("from_number") or "")
    desired = _inbound_urls()
    if not (auth_id and auth_token and number and desired):
        return None

    client = plivo.RestClient(auth_id=auth_id, auth_token=auth_token)
    try:
        number_resource = client.numbers.get(number)
    except Exception as exc:
        raise ProvisioningError(f"Number {number} is not in this tenant's Plivo account: {exc}") from exc
    application_uri = getattr(number_resource, "application", None) or ""
    app_id = application_uri.rstrip("/").rsplit("/", 1)[-1] if application_uri else ""

    application = None
    if app_id:
        try:
            application = client.applications.get(app_id)
        except Exception:
            application = None  # attached to an Application this account can't see

    if application is not None:
        current = {key: getattr(application, key, None) for key in desired}
        if current == desired:
            return {"app_id": app_id, "number": number, "changed": False}
        client.applications.update(
            app_id,
            answer_url=desired["answer_url"], answer_method="POST",
            fallback_answer_url=desired["fallback_answer_url"], fallback_method="POST",
            hangup_url=desired["hangup_url"], hangup_method="POST",
        )
        return {"app_id": app_id, "number": number, "changed": True}

    created = client.applications.create(
        app_name=f"digidara-org-{tenant_id}-inbound",
        answer_url=desired["answer_url"], answer_method="POST",
        fallback_answer_url=desired["fallback_answer_url"], fallback_method="POST",
        hangup_url=desired["hangup_url"], hangup_method="POST",
    )
    app_id = getattr(created, "app_id", None) or _as_dict(created).get("app_id")
    if not app_id:
        raise ProvisioningError("Plivo did not return an application id")
    client.numbers.update(number=number, app_id=app_id)
    return {"app_id": app_id, "number": number, "changed": True}


def point_receptionists_to_number(
    db, tenant_id: int, new_number: str, previous_number: Optional[str] = None,
) -> int:
    """Move the tenant's receptionist(s) onto its newly provisioned number.

    Only receptionists still on the tenant's previous number, the shared
    platform number, or no number at all are moved -- one the tenant
    deliberately pointed at some other number of its own is left alone.
    """
    new_digits = canonical_indian_number(new_number)
    if not new_digits:
        return 0
    replaceable = {
        canonical_indian_number(value)
        for value in (previous_number, os.getenv("PLIVO_FROM_NUMBER"))
        if value
    }
    replaceable.discard(new_digits)
    cursor = db.cursor()
    cursor.execute(
        "SELECT id, phone_number_normalized FROM receptionists WHERE tenant_id=%s",
        (tenant_id,),
    )
    ids = [
        row["id"] for row in cursor.fetchall() or []
        if not (row.get("phone_number_normalized") or "")
        or canonical_indian_number(row["phone_number_normalized"]) in replaceable
    ]
    for receptionist_id in ids:
        cursor.execute(
            """UPDATE receptionists SET phone_number=%s, phone_number_normalized=%s
               WHERE id=%s AND tenant_id=%s""",
            (f"+{new_digits}", new_digits, receptionist_id, tenant_id),
        )
    db.commit()
    return len(ids)


def sync_all_tenant_inbound_applications(db) -> list[dict]:
    """Startup counterpart of sync_inbound_webhook_urls() for tenant-owned numbers."""
    cursor = db.cursor()
    cursor.execute(
        """SELECT DISTINCT tenant_id FROM plivo_compliance_applications
           WHERE provisioned_number IS NOT NULL AND provisioned_number <> ''"""
    )
    results = []
    for row in cursor.fetchall() or []:
        tenant_id = int(row["tenant_id"])
        try:
            outcome = ensure_tenant_inbound_application(db, tenant_id)
            results.append({"tenant_id": tenant_id, **(outcome or {"skipped": True})})
        except Exception as exc:
            results.append({"tenant_id": tenant_id, "error": str(exc)})
    return results


def provision_number(db, tenant_id: int, number: str, compliance_application_id: str) -> dict:
    """Buy a specific, customer-chosen number and hand it off to the org's subaccount.

    This is the one step in this module with a real, recurring cost — it
    should only ever run from an explicit, confirmed user action, never from
    a test or a background job.
    """
    # BUG-015: every rule is checked BEFORE the subaccount is created or anything is bought
    number_digits = validate_number_policy(number)
    _check_compliance_application(db, tenant_id, compliance_application_id, number_digits)
    subaccount = _ensure_subaccount(db, tenant_id)
    client = _main_account_client()
    try:
        client.numbers.buy(number=number, compliance_application_id=compliance_application_id)
        client.numbers.update(number=number, subaccount=subaccount["auth_id"])
    except Exception as exc:
        raise ProvisioningError(f"Could not provision number {number}: {exc}") from exc

    cursor = db.cursor()
    cursor.execute(
        """UPDATE plivo_compliance_applications
           SET provisioned_number=%s, subaccount_auth_id=%s
           WHERE tenant_id=%s AND plivo_compliance_id=%s""",
        (number, subaccount["auth_id"], tenant_id, compliance_application_id),
    )
    db.commit()

    from_number = f"+{number}" if not number.startswith("+") else number
    existing = tenant_credentials_service.get_credential(db, tenant_id, "plivo") or {}
    previous_number = existing.get("from_number")
    tenant_credentials_service.set_credential(db, tenant_id, "plivo", {
        **existing, "from_number": from_number,
    })

    # The number is already bought at this point, so an inbound-setup hiccup
    # must not fail the purchase; it is reported and retried on next startup.
    inbound: dict = {}
    try:
        inbound = ensure_tenant_inbound_application(db, tenant_id) or {}
        inbound["receptionists_updated"] = point_receptionists_to_number(
            db, tenant_id, from_number, previous_number,
        )
    except Exception as exc:
        inbound = {"error": str(exc)}

    return {"number": number, "subaccount_auth_id": subaccount["auth_id"], "inbound": inbound}
