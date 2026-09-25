"""Small Google OIDC adapter. Tokens are verified and immediately discarded."""

from datetime import datetime, timezone
from urllib.parse import urlencode

import requests
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token as google_id_token


GOOGLE_AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"


class GoogleOidcError(Exception):
    pass


def authorization_url(config, state, nonce):
    query = urlencode({
        "client_id": config["GOOGLE_OIDC_CLIENT_ID"],
        "redirect_uri": config["GOOGLE_OIDC_REDIRECT_URI"],
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "prompt": "select_account",
    })
    return f"{GOOGLE_AUTHORIZATION_ENDPOINT}?{query}"


def exchange_code(config, code):
    try:
        response = requests.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                "code": code,
                "client_id": config["GOOGLE_OIDC_CLIENT_ID"],
                "client_secret": config["GOOGLE_OIDC_CLIENT_SECRET"],
                "redirect_uri": config["GOOGLE_OIDC_REDIRECT_URI"],
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise GoogleOidcError("Google token exchange failed") from exc
    token = payload.get("id_token")
    if not token:
        raise GoogleOidcError("Google did not return an ID token")
    return token


def verify_id_token(config, encoded_token):
    try:
        claims = google_id_token.verify_oauth2_token(
            encoded_token,
            GoogleRequest(),
            config["GOOGLE_OIDC_CLIENT_ID"],
        )
    except (GoogleAuthError, ValueError, TypeError) as exc:
        raise GoogleOidcError("Google ID token verification failed") from exc

    issuer = claims.get("iss")
    if issuer not in {"https://accounts.google.com", "accounts.google.com"}:
        raise GoogleOidcError("Invalid Google issuer")
    issued_at = claims.get("iat")
    now = datetime.now(timezone.utc).timestamp()
    if not isinstance(issued_at, (int, float)) or issued_at > now + 60:
        raise GoogleOidcError("Invalid Google token issue time")
    return claims
