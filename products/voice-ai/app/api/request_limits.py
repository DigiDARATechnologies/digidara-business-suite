"""Request-size and rate limits for cost-incurring endpoints.

BUG-008: nothing bounded how much data a request could carry or how often an
authenticated user could trigger paid work (LLM chat, outbound calls, bulk
uploads, text-to-speech, number/compliance provisioning). One user -- or one
leaked token -- could run up provider spend or exhaust memory with a huge upload.

* MaxBodySizeMiddleware rejects any HTTP request whose body exceeds
  MAX_REQUEST_BYTES (default 25 MB) with 413 -- by Content-Length up front and by
  counting streamed chunks for bodies that do not declare one.
* rate_limit(name, limit, window) is a FastAPI dependency: a per-caller sliding
  window (caller = the bearer token, else the client address) answering 429 with
  Retry-After. In-process, so the effective ceiling is limit x workers -- good
  enough to stop runaway spend; put a shared limiter in front for hard quotas.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

DEFAULT_MAX_REQUEST_BYTES = 25 * 1024 * 1024
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
MAX_BULK_ROWS = int(os.getenv("MAX_BULK_ROWS", "5000"))


def max_request_bytes() -> int:
    try:
        return max(1024, int(os.getenv("MAX_REQUEST_BYTES", str(DEFAULT_MAX_REQUEST_BYTES))))
    except ValueError:
        return DEFAULT_MAX_REQUEST_BYTES


class RequestTooLarge(Exception):
    pass


class MaxBodySizeMiddleware:
    """Pure ASGI middleware (BaseHTTPMiddleware would buffer the body first)."""

    def __init__(self, app):
        self.app = app

    async def _reject(self, send, limit: int) -> None:
        body = json.dumps({"detail": f"Request body is too large (limit {limit} bytes)"}).encode()
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = max_request_bytes()
        declared = dict(scope.get("headers") or []).get(b"content-length")
        if declared is not None:
            try:
                if int(declared) > limit:
                    await self._reject(send, limit)
                    return
            except ValueError:
                pass
        received = 0
        exceeded = False
        started = False

        async def counting_receive():
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    exceeded = True
                    raise RequestTooLarge()
            return message

        async def tracking_send(message):
            # FastAPI wraps body-parsing errors into its own 400; once we have seen
            # the limit break, whatever the app answers is replaced by our 413.
            nonlocal started
            if exceeded:
                if message["type"] == "http.response.start" and not started:
                    started = True
                    await self._reject(send, limit)
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, tracking_send)
        except RequestTooLarge:
            pass
        if exceeded and not started:
            await self._reject(send, limit)


class SlidingWindowLimiter:
    def __init__(self):
        self._hits: dict = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, key: tuple, limit: int, window_seconds: float) -> float:
        """Record a hit. Returns 0 if allowed, else the seconds until a slot frees."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return max(1.0, window_seconds - (now - hits[0]))
            hits.append(now)
            if len(self._hits) > 5000:  # keep the table bounded
                for stale in [k for k, v in self._hits.items() if not v or now - v[-1] >= window_seconds][:1000]:
                    self._hits.pop(stale, None)
            return 0.0


LIMITER = SlidingWindowLimiter()


def _caller(request: Request) -> str:
    authorization = request.headers.get("authorization") or ""
    if authorization:
        return "t:" + hashlib.sha256(authorization.encode("utf-8")).hexdigest()[:24]
    return "ip:" + (request.client.host if request.client else "unknown")


def _configured(name: str, default: int) -> int:
    env_name = "RATE_LIMIT_" + name.upper().replace("-", "_") + "_PER_MIN"
    try:
        return max(1, int(os.getenv(env_name, "").strip()))
    except ValueError:
        return default


def rate_limit(name: str, default_per_minute: int, window_seconds: float = 60.0):
    """FastAPI dependency: at most N calls per caller per window (env-tunable:
    RATE_LIMIT_<NAME>_PER_MIN)."""

    def dependency(request: Request) -> None:
        limit = _configured(name, default_per_minute)
        retry_after = LIMITER.check((name, _caller(request)), limit, window_seconds)
        if retry_after:
            raise HTTPException(
                status_code=429,
                detail=f"Too many requests for {name}. Try again in {int(retry_after)} seconds.",
                headers={"Retry-After": str(int(retry_after))},
            )

    return dependency
