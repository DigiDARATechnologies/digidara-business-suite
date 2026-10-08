import os
import threading
import time

from fastapi import HTTPException, Request, status


class RateLimiter:
    """In-memory, fixed-window rate limiter keyed by an arbitrary string.

    Single-process only -- state lives in a plain dict, not a shared store.
    That's fine for this app's current deployment (one backend container,
    one uvicorn worker per Dockerfile's CMD); if it's ever scaled to
    multiple worker processes or instances, each would count independently
    and this would need to move to a shared store (e.g. Redis) instead.
    """

    def __init__(self, sweep_interval: float = 120.0) -> None:
        # key -> (window_index, count, window_seconds). window_seconds is
        # stored per-entry since different callers use different windows,
        # and the sweep needs it to tell a stale bucket from a fresh one.
        self._buckets: dict[str, tuple[int, int, float]] = {}
        self._lock = threading.Lock()
        self._sweep_interval = sweep_interval
        self._last_sweep = time.monotonic()

    def hit(self, key: str, limit: int, window_seconds: float) -> tuple[bool, float]:
        """Record one request against `key`. Returns (allowed, retry_after_seconds)."""
        now = time.monotonic()
        window_index = int(now // window_seconds)
        with self._lock:
            self._sweep_locked(now)
            stored = self._buckets.get(key)
            count = stored[1] + 1 if stored and stored[0] == window_index else 1
            self._buckets[key] = (window_index, count, window_seconds)
        if count <= limit:
            return True, 0.0
        retry_after = window_seconds - (now - window_index * window_seconds)
        return False, max(retry_after, 1.0)

    def _sweep_locked(self, now: float) -> None:
        # Bounds memory growth under a distributed attack that rotates keys
        # (e.g. many source IPs) -- caller already holds self._lock.
        if now - self._last_sweep < self._sweep_interval:
            return
        self._last_sweep = now
        stale = [
            key
            for key, (window_index, _count, window_seconds) in self._buckets.items()
            if now // window_seconds - window_index > 1
        ]
        for key in stale:
            del self._buckets[key]


def client_ip(request: Request) -> str:
    """Best-effort client IP for rate-limit keying. Trusts the first
    X-Forwarded-For hop, which is the standard (and spoofable, absent a
    trusted reverse proxy stripping/overwriting client-supplied headers)
    approach -- acceptable here because IP is only one layer of the rate
    limiting on these routes, not the only one; the agent/account-aware
    layer alongside it doesn't depend on IP correctness at all.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first_hop = forwarded.split(",")[0].strip()
        if first_hop:
            return first_hop
    return request.client.host if request.client else "unknown"


def enforce(limiter: RateLimiter, key: str, limit: int, window_seconds: float) -> None:
    allowed, retry_after = limiter.hit(key, limit, window_seconds)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again shortly.",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )


# One limiter instance per protected surface so a burst on one (e.g. chat)
# can't exhaust bucket-sweep timing for an unrelated one (e.g. login).
chat_limiter = RateLimiter()
leads_limiter = RateLimiter()
auth_limiter = RateLimiter()
reply_limiter = RateLimiter()
poll_limiter = RateLimiter()

# Public widget/lead-capture endpoints: bounded per source IP (a single
# abusive visitor) and, independently, per agent (protects one business's AI
# spend/DB from a *distributed* attack spread across many IPs targeting the
# one agent_id they know about).
CHAT_IP_LIMIT = int(os.environ.get("RATE_LIMIT_CHAT_IP", 20))
CHAT_IP_WINDOW = float(os.environ.get("RATE_LIMIT_CHAT_IP_WINDOW", 60))
CHAT_AGENT_LIMIT = int(os.environ.get("RATE_LIMIT_CHAT_AGENT", 60))
CHAT_AGENT_WINDOW = float(os.environ.get("RATE_LIMIT_CHAT_AGENT_WINDOW", 60))

LEADS_IP_LIMIT = int(os.environ.get("RATE_LIMIT_LEADS_IP", 10))
LEADS_IP_WINDOW = float(os.environ.get("RATE_LIMIT_LEADS_IP_WINDOW", 60))
LEADS_AGENT_LIMIT = int(os.environ.get("RATE_LIMIT_LEADS_AGENT", 30))
LEADS_AGENT_WINDOW = float(os.environ.get("RATE_LIMIT_LEADS_AGENT_WINDOW", 60))

# The widget fetches history once per page load, so this only needs to
# absorb normal browsing (reloads, multi-page navigation), not chat volume.
CHAT_HISTORY_IP_LIMIT = int(os.environ.get("RATE_LIMIT_CHAT_HISTORY_IP", 30))
CHAT_HISTORY_IP_WINDOW = float(os.environ.get("RATE_LIMIT_CHAT_HISTORY_IP_WINDOW", 60))

# Auth endpoints: bounded per IP (brute force from one source) and,
# independently, per account/email (credential stuffing or reset-spam
# spread across many IPs against one target account).
SIGNUP_IP_LIMIT, SIGNUP_IP_WINDOW = 5, 300
LOGIN_IP_LIMIT, LOGIN_IP_WINDOW = 10, 300
LOGIN_ACCOUNT_LIMIT, LOGIN_ACCOUNT_WINDOW = 5, 300
FORGOT_PASSWORD_IP_LIMIT, FORGOT_PASSWORD_IP_WINDOW = 5, 300
FORGOT_PASSWORD_ACCOUNT_LIMIT, FORGOT_PASSWORD_ACCOUNT_WINDOW = 3, 900
RESET_PASSWORD_IP_LIMIT, RESET_PASSWORD_IP_WINDOW = 10, 300
ADMIN_OTP_IP_LIMIT, ADMIN_OTP_IP_WINDOW = 10, 300


def enforce_chat_limits(request: Request, agent_id: str) -> None:
    enforce(chat_limiter, f"ip:{client_ip(request)}", CHAT_IP_LIMIT, CHAT_IP_WINDOW)
    enforce(chat_limiter, f"agent:{agent_id}", CHAT_AGENT_LIMIT, CHAT_AGENT_WINDOW)


def enforce_chat_history_limits(request: Request) -> None:
    enforce(chat_limiter, f"history:ip:{client_ip(request)}", CHAT_HISTORY_IP_LIMIT, CHAT_HISTORY_IP_WINDOW)


def enforce_leads_limits(request: Request, agent_id: str) -> None:
    enforce(leads_limiter, f"ip:{client_ip(request)}", LEADS_IP_LIMIT, LEADS_IP_WINDOW)
    enforce(leads_limiter, f"agent:{agent_id}", LEADS_AGENT_LIMIT, LEADS_AGENT_WINDOW)


def enforce_signup_limits(request: Request) -> None:
    enforce(auth_limiter, f"signup:ip:{client_ip(request)}", SIGNUP_IP_LIMIT, SIGNUP_IP_WINDOW)


def enforce_login_limits(request: Request, email: str) -> None:
    enforce(auth_limiter, f"login:ip:{client_ip(request)}", LOGIN_IP_LIMIT, LOGIN_IP_WINDOW)
    enforce(auth_limiter, f"login:account:{email}", LOGIN_ACCOUNT_LIMIT, LOGIN_ACCOUNT_WINDOW)


def enforce_forgot_password_limits(request: Request, email: str) -> None:
    enforce(auth_limiter, f"forgot:ip:{client_ip(request)}", FORGOT_PASSWORD_IP_LIMIT, FORGOT_PASSWORD_IP_WINDOW)
    enforce(
        auth_limiter, f"forgot:account:{email}", FORGOT_PASSWORD_ACCOUNT_LIMIT, FORGOT_PASSWORD_ACCOUNT_WINDOW
    )


def enforce_reset_password_limits(request: Request) -> None:
    enforce(auth_limiter, f"reset:ip:{client_ip(request)}", RESET_PASSWORD_IP_LIMIT, RESET_PASSWORD_IP_WINDOW)


def enforce_admin_otp_limits(request: Request) -> None:
    enforce(auth_limiter, f"admin-otp:ip:{client_ip(request)}", ADMIN_OTP_IP_LIMIT, ADMIN_OTP_IP_WINDOW)


def enforce_reply_limits(tenant_id: str) -> None:
    """Owner replies from the dashboard: generous for a person typing, a hard stop for a runaway script."""
    enforce(reply_limiter, f"reply:{tenant_id}", 60, 60)


def enforce_poll_limits(request: Request, visitor_id: str) -> None:
    """The widget checks for new human replies every few seconds while it is open."""
    enforce(poll_limiter, f"poll:{client_ip(request)}:{visitor_id[:64]}", 90, 60)
