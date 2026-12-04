"""Progressive per-account + per-IP lockout and exponential backoff (Redis + in-memory fallback)."""
import hashlib
import logging
import os
import threading
import time
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

_MEMORY_LOCK = threading.Lock()
_MEMORY_STORE: dict[str, dict] = {}
_REDIS_CLIENT = None


def _get_redis():
    global _REDIS_CLIENT
    if _REDIS_CLIENT is not None:
        return _REDIS_CLIENT
    uri = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    if uri.startswith(("redis://", "rediss://")):
        try:
            import redis
            _REDIS_CLIENT = redis.from_url(uri, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)
            _REDIS_CLIENT.ping()
            return _REDIS_CLIENT
        except Exception:
            _REDIS_CLIENT = None
    return None


def _max_attempts() -> int:
    return max(1, int(os.environ.get("LOCKOUT_MAX_ATTEMPTS", "5")))


def _base_seconds() -> int:
    return max(1, int(os.environ.get("LOCKOUT_BASE_SECONDS", "30")))


def _max_seconds() -> int:
    return max(_base_seconds(), int(os.environ.get("LOCKOUT_MAX_SECONDS", "900")))


def _account_digest(identifier: str) -> str:
    return hashlib.sha256(str(identifier or "").strip().lower().encode("utf-8")).hexdigest()[:32]


def _keys(identifier: str, ip_address: Optional[str]) -> Tuple[str, str]:
    acc_key = f"lockout:acct:{_account_digest(identifier)}"
    ip_key = f"lockout:ip:{ip_address or 'unknown'}"
    return acc_key, ip_key


def _compute_backoff(failures: int) -> int:
    threshold = _max_attempts()
    if failures < threshold:
        return 0
    exponent = min(failures - threshold, 8)
    return min(_max_seconds(), _base_seconds() * (2 ** exponent))


def is_locked(identifier: str, ip_address: Optional[str]) -> Tuple[bool, int]:
    """Return (locked, retry_after_seconds) if either account or IP is currently locked out."""
    now = time.time()
    keys = _keys(identifier, ip_address)
    client = _get_redis()
    if client is not None:
        try:
            max_ttl = 0
            for key in keys:
                locked_until = client.hget(key, "locked_until")
                if locked_until:
                    remaining = int(float(locked_until) - now)
                    if remaining > max_ttl:
                        max_ttl = remaining
            return (max_ttl > 0, max(0, max_ttl))
        except Exception:
            logger.warning("redis_lockout_check_failed")

    with _MEMORY_LOCK:
        max_ttl = 0
        for key in keys:
            entry = _MEMORY_STORE.get(key)
            if entry and entry.get("locked_until", 0) > now:
                remaining = int(entry["locked_until"] - now)
                if remaining > max_ttl:
                    max_ttl = remaining
        return (max_ttl > 0, max(0, max_ttl))


def record_failure(identifier: str, ip_address: Optional[str]) -> Tuple[bool, int]:
    """Increment failure counters for account and IP and apply exponential backoff on threshold."""
    now = time.time()
    keys = _keys(identifier, ip_address)
    client = _get_redis()
    max_lock_ttl = 0
    if client is not None:
        try:
            for key in keys:
                failures = int(client.hincrby(key, "failures", 1))
                backoff = _compute_backoff(failures)
                if backoff > 0:
                    client.hset(key, "locked_until", str(now + backoff))
                    max_lock_ttl = max(max_lock_ttl, backoff)
                client.expire(key, max(_max_seconds() * 2, 1800))
            return (max_lock_ttl > 0, max_lock_ttl)
        except Exception:
            logger.warning("redis_lockout_record_failed")

    with _MEMORY_LOCK:
        for key in keys:
            entry = _MEMORY_STORE.setdefault(key, {"failures": 0, "locked_until": 0.0})
            entry["failures"] += 1
            backoff = _compute_backoff(entry["failures"])
            if backoff > 0:
                entry["locked_until"] = now + backoff
                max_lock_ttl = max(max_lock_ttl, backoff)
        return (max_lock_ttl > 0, max_lock_ttl)


def reset_failures(identifier: str, ip_address: Optional[str] = None) -> None:
    """Clear lockout counters on successful login or explicit admin unlock."""
    acc_key, ip_key = _keys(identifier, ip_address)
    targets = [acc_key] + ([ip_key] if ip_address else [])
    client = _get_redis()
    if client is not None:
        try:
            client.delete(*targets)
            return
        except Exception:
            logger.warning("redis_lockout_reset_failed")

    with _MEMORY_LOCK:
        for key in targets:
            _MEMORY_STORE.pop(key, None)


def clear_all_lockouts_for_tests() -> None:
    with _MEMORY_LOCK:
        _MEMORY_STORE.clear()
