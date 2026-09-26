"""Minimal Google OpenID Connect client (authorization-code flow).

Google proves who the person is; People still decides whether that person has
an account, in which workspace, and with which role. Google's tokens are
verified and discarded -- nothing from Google is stored except the stable
account id (``sub``) and the verified email.
"""
from __future__ import annotations

import time
from urllib.parse import urlencode

import jwt
import requests

GOOGLE_AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URI = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")

_jwks_client = None


class GoogleOidcError(Exception):
    pass


def authorization_url(client_id: str, redirect_uri: str, state: str, nonce: str) -> str:
    return GOOGLE_AUTHORIZATION_ENDPOINT + "?" + urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "prompt": "select_account",
    })


def exchange_code(client_id: str, client_secret: str, redirect_uri: str, code: str) -> str:
    try:
        response = requests.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise GoogleOidcError("Google token exchange failed") from exc
    token = payload.get("id_token") if isinstance(payload, dict) else None
    if not token:
        raise GoogleOidcError("Google did not return an ID token")
    return token


def _signing_key(encoded_token: str):
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = jwt.PyJWKClient(GOOGLE_JWKS_URI, cache_keys=True, lifespan=3600)
    return _jwks_client.get_signing_key_from_jwt(encoded_token).key


def verify_id_token(client_id: str, encoded_token: str, expected_nonce: str) -> dict:
    """Signature (Google's published keys), audience, issuer, expiry, nonce and a
    verified email are all required; anything else raises GoogleOidcError."""
    try:
        claims = jwt.decode(
            encoded_token,
            _signing_key(encoded_token),
            algorithms=["RS256"],
            audience=client_id,
            options={"require": ["iss", "aud", "exp", "iat", "sub"]},
            leeway=60,
        )
    except Exception as exc:  # PyJWT / JWKS fetch errors
        raise GoogleOidcError("Google ID token verification failed") from exc
    return validate_claims(claims, client_id, expected_nonce)


def validate_claims(claims: dict, client_id: str, expected_nonce: str) -> dict:
    import hmac

    now = time.time()
    checks = (
        claims.get("aud") == client_id,
        str(claims.get("iss") or "") in GOOGLE_ISSUERS,
        isinstance(claims.get("exp"), (int, float)) and claims["exp"] > now - 60,
        isinstance(claims.get("iat"), (int, float)) and claims["iat"] <= now + 60,
        hmac.compare_digest(str(claims.get("nonce") or ""), str(expected_nonce or "")) and bool(expected_nonce),
        claims.get("email_verified") is True,
        bool(str(claims.get("sub") or "").strip()),
        bool(str(claims.get("email") or "").strip()),
    )
    if not all(checks):
        raise GoogleOidcError("Google identity claims were not acceptable")
    return claims
