"""Optional customer GSTIN for GST input-credit on Razorpay invoices.

13 Nov 2026 (user request): every plan/number checkout first offers an
optional GSTIN + business name. It is stored on the workspace and set on the
workspace's Razorpay customer, which Razorpay prints on subscription invoices
(our own GSTIN is configured in the Razorpay dashboard).
"""
from __future__ import annotations

import re
from typing import Any, Optional

from fastapi import HTTPException

_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_checksum_ok(gstin: str) -> bool:
    total = 0
    for i, ch in enumerate(gstin[:14]):
        product = _CHARS.index(ch) * (2 if i % 2 else 1)
        total += product // 36 + product % 36
    return _CHARS[(36 - total % 36) % 36] == gstin[14]


def normalize_gstin(value: Optional[str]) -> Optional[str]:
    """'' / None -> None (GSTIN is optional); otherwise a valid GSTIN or 422."""
    gstin = re.sub(r"\s+", "", value or "").upper()
    if not gstin:
        return None
    if not _GSTIN_RE.match(gstin) or not gstin_checksum_ok(gstin):
        raise HTTPException(422, "Enter a valid 15-character GSTIN, or leave it blank.")
    if not 1 <= int(gstin[:2]) <= 38 and gstin[:2] != "97":
        raise HTTPException(422, "Enter a valid 15-character GSTIN, or leave it blank.")
    return gstin


def get(db: Any, tenant_id: int) -> dict:
    c = db.cursor()
    c.execute("SELECT billing_gstin, billing_legal_name FROM tenants WHERE id=%s", (tenant_id,))
    row = c.fetchone() or {}
    return {"gstin": row.get("billing_gstin") or "", "legal_name": row.get("billing_legal_name") or ""}


def save(db: Any, tenant_id: int, gstin: Optional[str], legal_name: Optional[str]) -> dict:
    gstin = normalize_gstin(gstin)
    name = re.sub(r"\s+", " ", legal_name or "").strip()[:200] or None
    if gstin and not name:
        raise HTTPException(422, "Enter the business name registered with this GSTIN.")
    c = db.cursor()
    c.execute(
        "UPDATE tenants SET billing_gstin=%s, billing_legal_name=%s WHERE id=%s",
        (gstin, name, tenant_id),
    )
    c.execute("SELECT razorpay_customer_id FROM tenants WHERE id=%s", (tenant_id,))
    customer_id = (c.fetchone() or {}).get("razorpay_customer_id")
    db.commit()
    if customer_id and gstin:
        sync_customer(customer_id, gstin, name)
    return get(db, tenant_id)


def sync_customer(customer_id: str, gstin: Optional[str], legal_name: Optional[str]) -> None:
    """Best effort: a Razorpay hiccup must never block the payment itself."""
    if not customer_id or not gstin:
        return
    from app.services import razorpay_service as provider
    try:
        provider.edit_customer(customer_id, gstin=gstin, name=legal_name)
    except Exception as exc:
        print(f"[GSTDetails] Razorpay customer update failed | error={type(exc).__name__}")
