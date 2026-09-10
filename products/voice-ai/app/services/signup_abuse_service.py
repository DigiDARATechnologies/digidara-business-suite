"""Self-service workspace signup abuse controls.

Two independent checks, both applied only to open, unauthenticated
workspace registration (`POST /auth/workspaces`) -- not Google sign-in,
since Google has already verified that email itself:

- Disposable/throwaway email domains: a static, self-contained blocklist.
  No external dependency, always enforced.
- CAPTCHA verification: a thin wrapper around Google reCAPTCHA (v2/v3) or
  Cloudflare Turnstile, selected by whichever secret env var is set. With
  neither configured, this is a deliberate no-op (logs once) rather than a
  hard failure -- provisioning a real site key/secret pair is an action
  only whoever owns the Google Cloud / Cloudflare account can take, so
  until that happens this must not block signup entirely. See
  docs/engineering-handbook/DEPLOYMENT_GUIDE.md "Signup CAPTCHA
  Provisioning" for how to obtain one.
"""

from __future__ import annotations

import os

import requests

_RECAPTCHA_VERIFY_URL = "https://www.google.com/recaptcha/api/siteverify"
_TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"

_CAPTCHA_NOT_CONFIGURED_WARNED = False


class DisposableEmailError(ValueError):
    """The email's domain is a known disposable/throwaway provider."""


class CaptchaVerificationError(ValueError):
    """The CAPTCHA token was missing, invalid, or failed verification."""


# Self-contained, no external lookup. Covers the handful of providers that
# actually show up in real-world signup-abuse scripting -- not exhaustive
# (new disposable domains appear constantly), but removes the trivial,
# well-known ones for free.
DISPOSABLE_EMAIL_DOMAINS = {
    "mailinator.com", "guerrillamail.com", "guerrillamail.info", "guerrillamail.biz",
    "10minutemail.com", "10minutemail.net", "temp-mail.org", "tempmail.com",
    "throwawaymail.com", "yopmail.com", "yopmail.net", "trashmail.com",
    "getnada.com", "maildrop.cc", "mintemail.com", "sharklasers.com",
    "dispostable.com", "fakeinbox.com", "mailnesia.com", "moakt.com",
    "spamgourmet.com", "tempinbox.com", "mytemp.email", "emailondeck.com",
    "discard.email", "mohmal.com", "burnermail.io", "mailcatch.com",
}


def reject_disposable_email(email: str) -> None:
    """Raises DisposableEmailError if the email's domain is a known throwaway provider."""
    domain = email.strip().lower().rsplit("@", 1)[-1]
    if domain in DISPOSABLE_EMAIL_DOMAINS:
        raise DisposableEmailError(
            "Please sign up with a permanent email address -- "
            f"{domain} is a disposable/throwaway email provider"
        )


def verify_captcha(token: str | None) -> None:
    """Verifies a reCAPTCHA/Turnstile token against whichever secret is configured.

    No-op (logs once, does not raise) when neither RECAPTCHA_SECRET_KEY nor
    TURNSTILE_SECRET_KEY is set -- see the module docstring for why.
    """
    global _CAPTCHA_NOT_CONFIGURED_WARNED
    recaptcha_secret = os.getenv("RECAPTCHA_SECRET_KEY", "").strip()
    turnstile_secret = os.getenv("TURNSTILE_SECRET_KEY", "").strip()

    if not recaptcha_secret and not turnstile_secret:
        if not _CAPTCHA_NOT_CONFIGURED_WARNED:
            print(
                "[SignupAbuse][WARN] No RECAPTCHA_SECRET_KEY or TURNSTILE_SECRET_KEY "
                "configured -- signup CAPTCHA verification is disabled. See "
                "docs/engineering-handbook/DEPLOYMENT_GUIDE.md 'Signup CAPTCHA Provisioning'."
            )
            _CAPTCHA_NOT_CONFIGURED_WARNED = True
        return

    if not token:
        raise CaptchaVerificationError("CAPTCHA verification is required to sign up")

    secret, verify_url = (
        (recaptcha_secret, _RECAPTCHA_VERIFY_URL)
        if recaptcha_secret
        else (turnstile_secret, _TURNSTILE_VERIFY_URL)
    )
    try:
        resp = requests.post(
            verify_url, data={"secret": secret, "response": token}, timeout=5,
        )
        resp.raise_for_status()
        result = resp.json()
    except requests.RequestException as exc:
        raise CaptchaVerificationError("CAPTCHA verification service is unavailable") from exc

    if not result.get("success"):
        raise CaptchaVerificationError("CAPTCHA verification failed")
