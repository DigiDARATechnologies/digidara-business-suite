"""Mandatory tenant-scoped database execution helpers (F-07)."""
import re
from flask import g


class TenantScopeError(RuntimeError):
    """Raised when a tenant-scoped query is attempted without an active tenant_id or tenant predicate."""


_TENANT_CLAUSE_RE = re.compile(r"\btenant_id\b", re.IGNORECASE)


def require_tenant_scope(tenant_id=None) -> int:
    tid = tenant_id if tenant_id is not None else getattr(g, "tenant_id", None)
    if tid is None:
        raise TenantScopeError("Tenant context (tenant_id) is required for this operation.")
    return int(tid)


def scoped_execute(cursor, sql: str, params=(), tenant_id=None):
    """Execute a parameterized SQL query only if it references tenant_id and has a valid tenant_id."""
    tid = require_tenant_scope(tenant_id)
    if not _TENANT_CLAUSE_RE.search(sql or ""):
        raise TenantScopeError("Refusing to execute tenant-scoped query without tenant_id predicate.")
    return cursor.execute(sql, params), tid
