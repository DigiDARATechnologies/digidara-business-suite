"""Mint a short-lived token that lets a person who just logged into
People be recognized by CRM too, without a second login. See
products/crm/backend/routes/auth.py::sso_login for the receiving side.

Deliberately NOT the same contract as shared_identity.py -- that module
is a service-to-service trust contract (an API call asserting "this
request is really from tenant X of service Y"), not a user-identity
handoff. This is a much smaller, purpose-built token for one thing:
let CRM trust a login that already happened here, for the person who
just proved who they are with a real password.

Security notes:
- 120s expiry: long enough for an immediate redirect, short enough that
  a leaked token (e.g. in a browser history or referrer header) is
  useless shortly after.
- No replay protection beyond the short expiry -- a token could in
  principle be reused within that window. Acceptable for a first,
  real version; revisit with a used-jti cache if this needs to be
  hardened further.
- Carries the verified People tenant membership plus email/name/role -- never a password or People's own
  session token.
"""
from __future__ import annotations

import datetime

import jwt

from config import Config

CRM_SSO_TOKEN_TTL_SECONDS = 120


def issue_crm_sso_token(email: str, name: str, role: str, tenant_id: int) -> str | None:
    """Returns None (not an error) when PEOPLE_CRM_SSO_SECRET isn't
    configured -- shared login is opt-in infrastructure, not something
    every deployment is required to have set up."""
    secret = Config.PEOPLE_CRM_SSO_SECRET
    if not secret:
        return None
    if isinstance(tenant_id, bool) or not isinstance(tenant_id, int) or tenant_id <= 0:
        raise ValueError("An active People tenant membership is required for CRM SSO")
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "iss": "people",
        "aud": "crm",
        "email": email,
        "name": name,
        "role": role,
        "people_tenant_id": tenant_id,
        "iat": now,
        "exp": now + datetime.timedelta(seconds=CRM_SSO_TOKEN_TTL_SECONDS),
    }
    return jwt.encode(payload, secret, algorithm="HS256")
