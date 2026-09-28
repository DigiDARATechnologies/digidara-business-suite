"""Google sign-in (OpenID Connect authorization-code flow).

Only the server talks to Google: the browser is redirected to Google's consent
page, Google redirects back to our callback with a one-time code, and the
backend exchanges that code for an ID token which is verified here against
Google's published signing keys before any account is looked up or created.
"""
import os
from urllib.parse import urlencode

import httpx
import jwt

AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
JWKS_URI = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")

_jwk_client: jwt.PyJWKClient | None = None


class GoogleAuthError(Exception):
    """Raised for any failure verifying a Google sign-in; the message is safe to log, not to show."""


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def client_id() -> str:
    return os.environ.get("GOOGLE_CLIENT_ID", "").strip()


def client_secret() -> str:
    return os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()


def redirect_uri() -> str:
    return os.environ.get("GOOGLE_REDIRECT_URI", "").strip()


def is_enabled() -> bool:
    return _flag("GOOGLE_OIDC_ENABLED") and bool(client_id() and client_secret() and redirect_uri())


def signup_enabled() -> bool:
    return is_enabled() and _flag("GOOGLE_SIGNUP_ENABLED")


def authorization_url(state: str, nonce: str) -> str:
    params = {
        "client_id": client_id(),
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "prompt": "select_account",
    }
    return f"{AUTHORIZATION_ENDPOINT}?{urlencode(params)}"


def exchange_code(code: str) -> str:
    """Swap the authorization code for Google's ID token (a signed JWT)."""
    try:
        response = httpx.post(
            TOKEN_ENDPOINT,
            data={
                "code": code,
                "client_id": client_id(),
                "client_secret": client_secret(),
                "redirect_uri": redirect_uri(),
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
    except httpx.HTTPError as exc:
        raise GoogleAuthError(f"token endpoint unreachable: {exc.__class__.__name__}") from exc
    if response.status_code != 200:
        raise GoogleAuthError(f"token endpoint returned {response.status_code}")
    id_token = response.json().get("id_token")
    if not id_token:
        raise GoogleAuthError("token response had no id_token")
    return id_token


def _signing_key(id_token: str):
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = jwt.PyJWKClient(JWKS_URI, cache_keys=True)
    return _jwk_client.get_signing_key_from_jwt(id_token).key


def verify_id_token(id_token: str, expected_nonce: str) -> dict:
    """Verify signature, audience, issuer, expiry and nonce; return the claims."""
    try:
        claims = jwt.decode(
            id_token,
            _signing_key(id_token),
            algorithms=["RS256"],
            audience=client_id(),
            options={"require": ["exp", "iat", "sub", "aud", "iss"]},
            leeway=60,
        )
    except jwt.PyJWTError as exc:
        raise GoogleAuthError(f"id_token rejected: {exc.__class__.__name__}") from exc
    return validate_claims(claims, expected_nonce)


def validate_claims(claims: dict, expected_nonce: str) -> dict:
    if claims.get("iss") not in ISSUERS:
        raise GoogleAuthError("unexpected issuer")
    if not expected_nonce or claims.get("nonce") != expected_nonce:
        raise GoogleAuthError("nonce mismatch")
    if not claims.get("sub"):
        raise GoogleAuthError("missing subject")
    email = str(claims.get("email") or "").strip().lower()
    if not email or claims.get("email_verified") is not True:
        raise GoogleAuthError("email missing or not verified by Google")
    return {"sub": str(claims["sub"]), "email": email, "name": str(claims.get("name") or "").strip()}
