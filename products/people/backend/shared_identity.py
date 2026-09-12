"""DigiDARA Business Suite shared service-identity contract.

This is the People reference implementation. Credentials are injected by the
runtime and are never persisted or returned by an API. Consumer products must
implement the same claim validation before accepting tenant-scoped work.
"""

from __future__ import annotations

import json
import os
import secrets
import time
from dataclasses import dataclass
from typing import Iterable

import jwt


ISSUER = "digidara-business-suite"
CONTRACT_VERSION = 1
DEFAULT_TOKEN_TTL_SECONDS = 60
MAX_TOKEN_TTL_SECONDS = 300
MAX_TENANT_ID = 9_223_372_036_854_775_807
REGISTRY_ENV = "DIGIDARA_SERVICE_IDENTITIES_JSON"


class ServiceIdentityError(ValueError):
    """A service credential or its requested authority is invalid."""


@dataclass(frozen=True)
class ServiceContext:
    service_id: str
    tenant_id: str
    audience: str
    scopes: frozenset[str]
    token_id: str

    def safe_log_fields(self) -> dict:
        """Return identifiers safe for structured logs and audit metadata."""
        return {
            "service_id": self.service_id,
            "tenant_id": self.tenant_id,
            "audience": self.audience,
            "scopes": sorted(self.scopes),
            "token_id": self.token_id,
        }


def canonical_tenant_id(value: object) -> str:
    """Validate a People BIGINT tenant ID and return its API representation."""
    if isinstance(value, bool):
        raise ServiceIdentityError("tenant_id is invalid")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.isascii() and value.isdigit():
        if value != str(int(value)):
            raise ServiceIdentityError("tenant_id is not canonical")
        number = int(value)
    else:
        raise ServiceIdentityError("tenant_id is invalid")
    if number < 1 or number > MAX_TENANT_ID:
        raise ServiceIdentityError("tenant_id is invalid")
    return str(number)


def _string_set(value: object, field: str) -> frozenset[str]:
    if not isinstance(value, list) or not value:
        raise ServiceIdentityError(f"{field} must be a non-empty list")
    result = frozenset(item.strip() for item in value if isinstance(item, str) and item.strip())
    if len(result) != len(value):
        raise ServiceIdentityError(f"{field} contains an invalid value")
    return result


def _registry() -> dict[str, dict]:
    raw = os.environ.get(REGISTRY_ENV, "")
    if not raw:
        raise ServiceIdentityError("service identity registry is not configured")
    try:
        parsed = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ServiceIdentityError("service identity registry is invalid") from exc
    if not isinstance(parsed, dict) or not parsed:
        raise ServiceIdentityError("service identity registry is invalid")
    return parsed


def _credential(key_id: str) -> dict:
    record = _registry().get(key_id)
    if not isinstance(record, dict) or record.get("enabled") is not True:
        raise ServiceIdentityError("service credential is unknown or disabled")
    secret = record.get("secret")
    service_id = record.get("service_id")
    if not isinstance(secret, str) or len(secret) < 32:
        raise ServiceIdentityError("service credential is invalid")
    if not isinstance(service_id, str) or not service_id.strip():
        raise ServiceIdentityError("service identity is invalid")
    return record


def issue_service_token(
    key_id: str,
    *,
    tenant_id: object,
    audience: str,
    scopes: Iterable[str],
    ttl_seconds: int = DEFAULT_TOKEN_TTL_SECONDS,
) -> str:
    """Mint a token within an injected credential's explicit authority."""
    record = _credential(key_id)
    tenant = canonical_tenant_id(tenant_id)
    allowed_tenants = frozenset(canonical_tenant_id(item) for item in record.get("tenant_ids", []))
    allowed_audiences = _string_set(record.get("audiences"), "audiences")
    allowed_scopes = _string_set(record.get("scopes"), "scopes")
    requested_scopes = frozenset(scopes)
    if tenant not in allowed_tenants:
        raise ServiceIdentityError("service is not authorized for tenant")
    if audience not in allowed_audiences:
        raise ServiceIdentityError("service is not authorized for audience")
    if not requested_scopes or not requested_scopes.issubset(allowed_scopes):
        raise ServiceIdentityError("service is not authorized for requested scopes")
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 1 <= ttl_seconds <= MAX_TOKEN_TTL_SECONDS:
        raise ServiceIdentityError("service token lifetime is invalid")
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "sub": record["service_id"],
        "aud": audience,
        "tid": tenant,
        "scope": sorted(requested_scopes),
        "iat": now,
        "exp": now + ttl_seconds,
        "jti": secrets.token_urlsafe(18),
        "ver": CONTRACT_VERSION,
    }
    return jwt.encode(claims, record["secret"], algorithm="HS256", headers={"kid": key_id})


def verify_service_token(
    token: str,
    *,
    audience: str,
    required_scope: str,
    expected_service_id: str | None = None,
) -> ServiceContext:
    """Authenticate and authorize a tenant-bound internal service token."""
    if not isinstance(token, str) or not token:
        raise ServiceIdentityError("service token is missing")
    try:
        header = jwt.get_unverified_header(token)
        key_id = header.get("kid")
        if header.get("alg") != "HS256" or not isinstance(key_id, str):
            raise ServiceIdentityError("service token header is invalid")
        record = _credential(key_id)
        claims = jwt.decode(
            token,
            record["secret"],
            algorithms=["HS256"],
            audience=audience,
            issuer=ISSUER,
            options={"require": ["iss", "sub", "aud", "tid", "scope", "iat", "exp", "jti", "ver"]},
        )
    except ServiceIdentityError:
        raise
    except jwt.PyJWTError as exc:
        raise ServiceIdentityError("service token is invalid or expired") from exc
    if claims.get("ver") != CONTRACT_VERSION:
        raise ServiceIdentityError("service token contract version is unsupported")
    if claims.get("aud") != audience:
        raise ServiceIdentityError("service token audience is invalid")
    if not isinstance(claims.get("iat"), int) or not isinstance(claims.get("exp"), int):
        raise ServiceIdentityError("service token timestamps are invalid")
    if claims["exp"] - claims["iat"] > MAX_TOKEN_TTL_SECONDS:
        raise ServiceIdentityError("service token lifetime exceeds policy")
    if not isinstance(claims.get("jti"), str) or not claims["jti"]:
        raise ServiceIdentityError("service token identity is invalid")
    if claims.get("sub") != record["service_id"]:
        raise ServiceIdentityError("service identity does not match credential")
    if expected_service_id and claims["sub"] != expected_service_id:
        raise ServiceIdentityError("service identity is not allowed")
    tenant = canonical_tenant_id(claims.get("tid"))
    allowed_tenants = frozenset(canonical_tenant_id(item) for item in record.get("tenant_ids", []))
    allowed_audiences = _string_set(record.get("audiences"), "audiences")
    allowed_scopes = _string_set(record.get("scopes"), "scopes")
    scopes = _string_set(claims.get("scope"), "scope")
    if tenant not in allowed_tenants or audience not in allowed_audiences:
        raise ServiceIdentityError("service token authority is invalid")
    if not scopes.issubset(allowed_scopes) or required_scope not in scopes:
        raise ServiceIdentityError("required service scope is missing")
    return ServiceContext(claims["sub"], tenant, audience, scopes, claims["jti"])


def require_matching_event_tenant(context: ServiceContext, event_tenant_id: object) -> str:
    """Bind informational event/body tenant identity to authenticated authority."""
    tenant = canonical_tenant_id(event_tenant_id)
    if tenant != context.tenant_id:
        raise ServiceIdentityError("event tenant does not match authenticated tenant")
    return tenant
