"""Atomic, tenant-scoped usage reservations and idempotent transactions."""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from functools import wraps

from extensions import db
from models import CrmTenantUsage, CrmUsageTransaction, Tenant
from services.entitlement_service import EntitlementError, get_plan_limit, get_usage as actual_usage, require_active_subscription
from services.subscription_catalog import AI_CREDIT_COSTS


MONTHLY_RESOURCES = {"ai_credits", "campaign_contacts"}


def period_for(resource_key: str, now: datetime | None = None) -> tuple[datetime, datetime]:
    now = now or datetime.utcnow()
    if resource_key in MONTHLY_RESOURCES:
        start = datetime(now.year, now.month, 1)
        end = datetime(now.year + (1 if now.month == 12 else 0), 1 if now.month == 12 else now.month + 1, 1)
        return start, end
    return datetime(1970, 1, 1), datetime(9999, 12, 31, 23, 59, 59)


def _lock_tenant(tenant_id: int) -> Tenant:
    tenant = Tenant.query.filter_by(id=tenant_id).with_for_update().first()
    if tenant is None:
        raise EntitlementError("Tenant access was not found.", "TENANT_ACCESS_DENIED", 403)
    require_active_subscription(tenant)
    return tenant


def _usage_row(tenant_id: int, resource_key: str, start: datetime, end: datetime) -> CrmTenantUsage:
    row = CrmTenantUsage.query.filter_by(
        tenant_id=tenant_id, resource_key=resource_key, period_start=start,
    ).with_for_update().first()
    if row is None:
        row = CrmTenantUsage(
            tenant_id=tenant_id,
            resource_key=resource_key,
            period_start=start,
            period_end=end,
            used_quantity=0,
            reserved_quantity=0,
        )
        db.session.add(row)
        db.session.flush()
    return row


def usage_summary(tenant_id: int, resource_key: str, now: datetime | None = None) -> dict[str, int | str | None]:
    start, end = period_for(resource_key, now)
    row = CrmTenantUsage.query.filter_by(tenant_id=tenant_id, resource_key=resource_key, period_start=start).first()
    tenant = db.session.get(Tenant, tenant_id)
    limit = get_plan_limit(tenant, resource_key)
    used = int(row.used_quantity or 0) if row else 0
    reserved = int(row.reserved_quantity or 0) if row else 0
    return {
        "resource": resource_key,
        "limit": limit,
        "used": used,
        "reserved": reserved,
        "remaining": None if limit is None else max(0, limit - used - reserved),
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
    }


def reserve(
    tenant_id: int,
    resource_key: str,
    quantity: int,
    operation: str,
    idempotency_key: str,
    *,
    created_by: int | None = None,
    metadata: dict | None = None,
) -> CrmUsageTransaction:
    quantity = int(quantity)
    if quantity <= 0:
        raise ValueError("quantity must be positive")
    key = str(idempotency_key or "").strip()[:190]
    if not key:
        raise ValueError("idempotency_key is required")

    tenant = _lock_tenant(tenant_id)
    existing = CrmUsageTransaction.query.filter_by(
        tenant_id=tenant_id, resource_key=resource_key, idempotency_key=key,
    ).with_for_update().first()
    if existing is not None and existing.status != "released":
        return existing

    start, end = period_for(resource_key)
    row = _usage_row(tenant_id, resource_key, start, end)
    limit = get_plan_limit(tenant, resource_key)
    used = int(row.used_quantity or 0) if resource_key in MONTHLY_RESOURCES else actual_usage(tenant, resource_key)
    reserved = int(row.reserved_quantity or 0)
    if limit is not None and used + reserved + quantity > limit:
        code = "AI_CREDIT_LIMIT_REACHED" if resource_key == "ai_credits" else "CAMPAIGN_LIMIT_REACHED" if resource_key == "campaign_contacts" else "RESOURCE_LIMIT_REACHED"
        raise EntitlementError(
            "Your current subscription has reached this usage limit.",
            code,
            409,
            resource=resource_key,
            limit=limit,
            used=used,
            reserved=reserved,
            requested=quantity,
        )
    if existing is not None:
        existing.status = "reserved"
        existing.quantity = quantity
        existing.operation = str(operation)[:80]
        existing.period_start = start
        existing.period_end = end
        existing.metadata_json = json.dumps(metadata, ensure_ascii=False, default=str) if metadata else None
        existing.created_by = created_by
        row.reserved_quantity = reserved + quantity
        db.session.flush()
        return existing
    transaction = CrmUsageTransaction(
        tenant_id=tenant_id,
        resource_key=resource_key,
        operation=str(operation)[:80],
        idempotency_key=key,
        quantity=quantity,
        status="reserved",
        period_start=start,
        period_end=end,
        metadata_json=json.dumps(metadata, ensure_ascii=False, default=str) if metadata else None,
        created_by=created_by,
    )
    row.reserved_quantity = reserved + quantity
    db.session.add(transaction)
    db.session.flush()
    return transaction


def commit(transaction: CrmUsageTransaction, count_usage: bool | None = None) -> CrmUsageTransaction:
    if transaction.status == "committed":
        return transaction
    if transaction.status != "reserved":
        raise ValueError(f"Cannot commit a {transaction.status} usage transaction")
    row = _usage_row(transaction.tenant_id, transaction.resource_key, transaction.period_start, transaction.period_end)
    row.reserved_quantity = max(0, int(row.reserved_quantity or 0) - int(transaction.quantity))
    if count_usage is None:
        count_usage = transaction.resource_key in MONTHLY_RESOURCES
    if count_usage:
        row.used_quantity = int(row.used_quantity or 0) + int(transaction.quantity)
    transaction.status = "committed"
    db.session.flush()
    return transaction


def release(transaction: CrmUsageTransaction) -> CrmUsageTransaction:
    if transaction.status == "released":
        return transaction
    if transaction.status == "committed":
        return transaction
    row = _usage_row(transaction.tenant_id, transaction.resource_key, transaction.period_start, transaction.period_end)
    row.reserved_quantity = max(0, int(row.reserved_quantity or 0) - int(transaction.quantity))
    transaction.status = "released"
    db.session.flush()
    return transaction


def meter_ai(operation: str):
    """Meter one user-facing AI operation without charging internal subcalls."""
    if operation not in AI_CREDIT_COSTS:
        raise ValueError(f"Unknown AI credit operation: {operation}")

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            from flask import g, request
            from routes.utils import current_user

            tenant_id = g.tenant.id
            supplied_key = str(request.headers.get("Idempotency-Key") or "").strip()
            key = f"ai:{operation}:{supplied_key or uuid.uuid4().hex}"
            try:
                transaction = reserve(
                    tenant_id,
                    "ai_credits",
                    AI_CREDIT_COSTS[operation],
                    operation,
                    key,
                    created_by=current_user().id,
                    metadata={"endpoint": request.endpoint},
                )
                db.session.commit()
            except EntitlementError as exc:
                db.session.rollback()
                return exc.response()

            try:
                result = fn(*args, **kwargs)
                status = result[1] if isinstance(result, tuple) and len(result) > 1 and isinstance(result[1], int) else getattr(result, "status_code", 200)
                transaction = db.session.get(CrmUsageTransaction, transaction.id)
                if status < 400:
                    commit(transaction)
                else:
                    release(transaction)
                db.session.commit()
                return result
            except Exception:
                db.session.rollback()
                transaction = db.session.get(CrmUsageTransaction, transaction.id)
                if transaction is not None:
                    release(transaction)
                    db.session.commit()
                raise
        return wrapper
    return decorator
