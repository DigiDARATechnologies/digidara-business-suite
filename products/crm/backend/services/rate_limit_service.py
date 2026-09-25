"""
Rate Limiting Service with Stabilization
Provides robust rate limiting with caching, error handling, and monitoring
"""

import hashlib
import hmac
import logging
import time
from datetime import datetime, timezone
from functools import wraps
from typing import Optional, Tuple

from flask import current_app, has_app_context
from extensions import db
from models import AuthRateLimit

logger = logging.getLogger(__name__)


class RateLimitError(Exception):
    """Base exception for rate limiting errors"""
    pass


class RateLimitDatabaseError(RateLimitError):
    """Exception for database-related rate limit errors"""
    pass


class RateLimitConfig:
    """Rate limit configuration with validation"""
    
    def __init__(self, config_key: str, default_value: str):
        self.config_key = config_key
        self.default_value = default_value
        self._limit = None
        self._parse_limit()
    
    def _parse_limit(self):
        """Parse rate limit string like '5 per minute'"""
        try:
            if has_app_context():
                config_value = current_app.config.get(self.config_key) or self.default_value
            else:
                config_value = self.default_value
            
            # Parse format: "5 per minute" or just "5"
            import re
            match = re.match(r"\s*(\d+)", str(config_value))
            if match:
                self._limit = max(1, int(match.group(1)))
            else:
                self._limit = int(self.default_value.split()[0])
        except Exception as e:
            logger.warning(f"Failed to parse rate limit config {self.config_key}: {e}")
            self._limit = int(self.default_value.split()[0])
    
    @property
    def limit(self) -> int:
        """Get the rate limit value"""
        return self._limit
    
    def refresh(self):
        """Refresh the configuration (useful for config changes)"""
        self._parse_limit()


class RateLimitBucket:
    """Represents a single rate limit bucket"""
    
    def __init__(self, scope: str, value: str, limit: int, window_seconds: int):
        self.scope = scope
        self.value = value
        self.limit = limit
        self.window_seconds = window_seconds
        self.attempts = 0
        self.expires_at = None
        self.bucket_hash = None
    
    def is_limited(self) -> bool:
        """Check if this bucket is rate limited"""
        return self.attempts > self.limit
    
    def retry_after(self) -> int:
        """Get seconds until bucket expires"""
        if not self.expires_at:
            return 0
        now = datetime.utcnow()
        delta = self.expires_at - now
        return max(1, int(delta.total_seconds())) if delta.total_seconds() > 0 else 0


class RateLimitService:
    """Stabilized rate limiting service with error handling and monitoring"""
    
    def __init__(self):
        self._cache = {}  # Simple in-memory cache for rate limits
        self._cache_ttl = 60  # Cache TTL in seconds
        self._stats = {
            'total_checks': 0,
            'cache_hits': 0,
            'database_errors': 0,
            'rate_limited': 0
        }
    
    def get_cache_key(self, scope: str, value: str, window_id: int) -> str:
        """Generate cache key for rate limit bucket"""
        return f"rate_limit:{scope}:{value}:{window_id}"
    
    def check_cache(self, cache_key: str) -> Optional[RateLimitBucket]:
        """Check cache for existing rate limit bucket"""
        if cache_key in self._cache:
            cached_data = self._cache[cache_key]
            if time.time() - cached_data['timestamp'] < self._cache_ttl:
                bucket = RateLimitBucket(
                    cached_data['scope'],
                    cached_data['value'],
                    cached_data['limit'],
                    cached_data['window_seconds']
                )
                bucket.attempts = cached_data['attempts']
                bucket.expires_at = cached_data['expires_at']
                bucket.bucket_hash = cached_data['bucket_hash']
                self._stats['cache_hits'] += 1
                return bucket
            else:
                # Cache expired, remove it
                del self._cache[cache_key]
        return None
    
    def set_cache(self, bucket: RateLimitBucket):
        """Cache a rate limit bucket"""
        cache_key = self.get_cache_key(
            bucket.scope,
            bucket.value,
            int(time.time() // bucket.window_seconds)
        )
        self._cache[cache_key] = {
            'scope': bucket.scope,
            'value': bucket.value,
            'limit': bucket.limit,
            'window_seconds': bucket.window_seconds,
            'attempts': bucket.attempts,
            'expires_at': bucket.expires_at,
            'bucket_hash': bucket.bucket_hash,
            'timestamp': time.time()
        }
    
    def get_rate_bucket_hash(self, scope: str, value: str, window_id: int) -> str:
        """Generate secure hash for rate limit bucket"""
        if not has_app_context():
            return hashlib.sha256(f"{scope}:{value}:{window_id}".encode()).hexdigest()
        
        signing_key = current_app.config["SECRET_KEY"].encode("utf-8")
        raw = f"{scope}:{value}:{window_id}".encode("utf-8")
        return hmac.new(signing_key, raw, hashlib.sha256).hexdigest()
    
    def increment_rate_bucket(
        self,
        scope: str,
        value: str,
        window_id: int,
        expires_at: datetime,
        now: datetime
    ) -> RateLimitBucket:
        """Increment rate limit bucket with database fallback"""
        bucket_hash = self.get_rate_bucket_hash(scope, value, window_id)
        
        # Try cache first
        cache_key = self.get_cache_key(scope, value, window_id)
        cached_bucket = self.check_cache(cache_key)
        if cached_bucket:
            # Update cache with new attempt
            cached_bucket.attempts += 1
            self.set_cache(cached_bucket)
            return cached_bucket
        
        # Cache miss, use database
        try:
            return self._increment_database_bucket(
                scope, value, window_id, expires_at, now, bucket_hash
            )
        except Exception as e:
            self._stats['database_errors'] += 1
            logger.error(f"Database error in rate limiting: {e}")
            
            # Fallback: create in-memory bucket to prevent total failure
            fallback_bucket = RateLimitBucket(scope, value, 5, 60)
            fallback_bucket.attempts = 1
            fallback_bucket.expires_at = expires_at
            fallback_bucket.bucket_hash = bucket_hash
            self.set_cache(fallback_bucket)
            return fallback_bucket
    
    def _increment_database_bucket(
        self,
        scope: str,
        value: str,
        window_id: int,
        expires_at: datetime,
        now: datetime,
        bucket_hash: str
    ) -> RateLimitBucket:
        """Increment rate limit bucket in database"""
        try:
            # Try to get existing row
            row = db.session.get(AuthRateLimit, bucket_hash, populate_existing=True)
            
            if row:
                # Update existing row
                row.attempts += 1
                row.updated_at = now
            else:
                # Create new row
                values = {
                    "bucket_hash": bucket_hash,
                    "scope": scope,
                    "attempts": 1,
                    "expires_at": expires_at,
                    "updated_at": now
                }
                row = AuthRateLimit(**values)
                db.session.add(row)
                db.session.flush()
            
            # Clean up expired rows
            self._cleanup_expired_buckets(now)
            
            db.session.commit()
            
            # Cache the result
            bucket = RateLimitBucket(scope, value, row.attempts, 0)
            bucket.expires_at = row.expires_at
            bucket.bucket_hash = bucket_hash
            self.set_cache(bucket)
            
            return bucket
            
        except Exception as e:
            db.session.rollback()
            raise RateLimitDatabaseError(f"Failed to increment rate bucket: {e}")
    
    def _cleanup_expired_buckets(self, now: datetime):
        """Clean up expired rate limit buckets"""
        try:
            deleted = AuthRateLimit.query.filter(
                AuthRateLimit.expires_at <= now
            ).delete(synchronize_session=False)
            if deleted > 0:
                logger.debug(f"Cleaned up {deleted} expired rate limit buckets")
        except Exception as e:
            logger.warning(f"Failed to cleanup expired buckets: {e}")
    
    def check_rate_limit(
        self,
        scope: str,
        value: str,
        limit: int,
        window_seconds: int
    ) -> Tuple[bool, int]:
        """
        Check rate limit for a given scope and value
        Returns (is_limited, retry_after_seconds)
        """
        self._stats['total_checks'] += 1
        
        try:
            now_epoch = time.time()
            window_id = int(now_epoch // window_seconds)
            expires_epoch = (window_id + 1) * window_seconds
            now = datetime.fromtimestamp(now_epoch, timezone.utc).replace(tzinfo=None)
            expires_at = datetime.fromtimestamp(expires_epoch, timezone.utc).replace(tzinfo=None)
            
            bucket = self.increment_rate_bucket(scope, value, window_id, expires_at, now)
            
            if bucket.is_limited():
                self._stats['rate_limited'] += 1
                return True, bucket.retry_after()
            
            return False, 0
            
        except RateLimitDatabaseError as e:
            logger.error(f"Rate limit database error, allowing request: {e}")
            # Fail open: allow request if rate limiting fails
            return False, 0
        except Exception as e:
            logger.error(f"Unexpected rate limit error, allowing request: {e}")
            return False, 0
    
    def get_stats(self) -> dict:
        """Get rate limiting statistics"""
        return self._stats.copy()
    
    def reset_stats(self):
        """Reset rate limiting statistics"""
        self._stats = {
            'total_checks': 0,
            'cache_hits': 0,
            'database_errors': 0,
            'rate_limited': 0
        }


# Global rate limit service instance
rate_limit_service = RateLimitService()


def consume_login_rate_limit(login: str) -> int:
    """
    Consume login rate limit with stabilization
    Returns retry_after seconds if limited, 0 otherwise
    """
    if not has_app_context():
        return 0
    
    if current_app.config.get("TESTING"):
        return 0
    
    window_seconds = max(10, int(current_app.config.get("AUTH_LOGIN_RATE_WINDOW_SECONDS") or 60))
    
    # Get client IP with error handling
    try:
        from routes.auth import client_ip
        address = client_ip()
    except Exception as e:
        logger.error(f"Failed to get client IP for rate limiting: {e}")
        address = "unknown"
    
    normalized_login = (login or "").strip().lower()
    
    # Configure rate limits
    rate_limits = [
        ("pair", f"{address}:{normalized_login}", "AUTH_LOGIN_RATE_LIMIT", 5),
        ("account", normalized_login, "AUTH_LOGIN_ACCOUNT_RATE_LIMIT", 5),
        ("ip", address, "AUTH_LOGIN_IP_RATE_LIMIT", 30),
    ]
    
    for scope, value, config_key, default_limit in rate_limits:
        try:
            config = RateLimitConfig(config_key, f"{default_limit} per minute")
            is_limited, retry_after = rate_limit_service.check_rate_limit(
                scope, value, config.limit, window_seconds
            )
            
            if is_limited:
                return retry_after
        except Exception as e:
            logger.error(f"Error checking rate limit for {scope}: {e}")
            continue
    
    return 0


def consume_google_start_rate_limit(tenant_slug: str) -> int:
    """
    Consume Google OAuth start rate limit with stabilization
    Returns retry_after seconds if limited, 0 otherwise
    """
    if not has_app_context():
        return 0
    
    if current_app.config.get("TESTING"):
        return 0
    
    window_seconds = max(10, int(current_app.config.get("AUTH_LOGIN_RATE_WINDOW_SECONDS") or 60))
    
    # Get client IP with error handling
    try:
        from routes.auth import client_ip
        address = client_ip()
    except Exception as e:
        logger.error(f"Failed to get client IP for rate limiting: {e}")
        address = "unknown"
    
    slug = str(tenant_slug or "").strip().lower()
    
    # Configure rate limits
    rate_limits = [
        ("google_pair", f"{address}:{slug}", "AUTH_GOOGLE_START_RATE_LIMIT", 10),
        ("google_ip", address, "AUTH_LOGIN_IP_RATE_LIMIT", 30),
    ]
    
    for scope, value, config_key, default_limit in rate_limits:
        try:
            config = RateLimitConfig(config_key, f"{default_limit} per minute")
            is_limited, retry_after = rate_limit_service.check_rate_limit(
                scope, value, config.limit, window_seconds
            )
            
            if is_limited:
                return retry_after
        except Exception as e:
            logger.error(f"Error checking rate limit for {scope}: {e}")
            continue
    
    return 0


def rate_limit_monitoring_decorator(func):
    """Decorator to add rate limit monitoring to endpoints"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            # Get current stats before
            stats_before = rate_limit_service.get_stats()
            
            result = func(*args, **kwargs)
            
            # Log stats after if there were changes
            stats_after = rate_limit_service.get_stats()
            if stats_after['total_checks'] > stats_before['total_checks']:
                logger.debug(f"Rate limit stats: {stats_after}")
            
            return result
        except Exception as e:
            logger.error(f"Error in rate limit monitoring: {e}")
            return func(*args, **kwargs)
    
    return wrapper