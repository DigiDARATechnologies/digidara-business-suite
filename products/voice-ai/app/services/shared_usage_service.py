"""Tenant-attributed ledger for DigiDARA-shared provider usage.

This ledger deliberately stores aggregate metering and opaque resource IDs,
not prompts, transcripts, sheet contents, or credentials.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def record_shared_service_usage(
    db: Any,
    *,
    tenant_id: int,
    provider: str,
    service: str,
    operation: str,
    quantity: int | float | Decimal = 1,
    unit: str = "request",
    estimated_cost_usd: int | float | Decimal | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    result: str = "success",
) -> None:
    """Record one metered shared-service operation for exactly one tenant."""
    if not isinstance(tenant_id, int) or tenant_id < 1:
        raise ValueError("A valid tenant_id is required for shared-service usage")
    if result not in {"success", "failure", "started"}:
        raise ValueError("Unsupported shared-service result")
    cursor = db.cursor()
    cursor.execute(
        """INSERT INTO shared_service_usage
           (tenant_id,provider,service,operation,quantity,unit,estimated_cost_usd,
            resource_type,resource_id,result)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            tenant_id, provider[:40], service[:60], operation[:60], quantity,
            unit[:30], estimated_cost_usd, resource_type[:60] if resource_type else None,
            resource_id[:100] if resource_id else None, result,
        ),
    )
    db.commit()
