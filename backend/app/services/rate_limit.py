"""In-memory login throttling, keyed by e-mail AND by client IP.

Rules
* ``LOGIN_MAX_ATTEMPTS`` failed attempts for one e-mail within ``LOGIN_LOCKOUT_MINUTES`` lock that
  e-mail for ``LOGIN_LOCKOUT_MINUTES`` (HTTP 429 ``too_many_attempts`` + ``Retry-After``).
* The client IP has its own counter with a higher threshold (``IP_ATTEMPTS_FACTOR`` x the e-mail
  limit): it slows password spraying across many accounts without locking out everybody who
  legitimately shares one address (NAT, reverse proxy, demo room).
* A successful login resets the e-mail counter only, never the IP counter.
* While a key is locked the password is not checked at all.

Limits of this prototype: counters live in the API process (lost on restart, multiplied by the
number of worker processes). Behind a reverse proxy the client IP is only meaningful when uvicorn
trusts the proxy headers (``--proxy-headers --forwarded-allow-ips``).
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from app.core.config import get_settings
from app.core.errors import AppError

IP_ATTEMPTS_FACTOR = 4
# Above this many tracked keys, expired entries are swept before adding new ones.
_SWEEP_THRESHOLD = 10_000

_Key = tuple[str, str]


@dataclass
class _Bucket:
    failures: list[float] = field(default_factory=list)
    locked_until: float = 0.0


class LoginRateLimiter:
    """Thread-safe failure counters with a lockout window."""

    def __init__(
        self,
        *,
        max_attempts: int,
        window_seconds: float,
        ip_max_attempts: int | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_attempts = max_attempts
        self.ip_max_attempts = (
            ip_max_attempts if ip_max_attempts is not None else max_attempts * IP_ATTEMPTS_FACTOR
        )
        self.window_seconds = window_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._buckets: dict[_Key, _Bucket] = {}

    def _limits(self, email: str, ip: str | None) -> list[tuple[_Key, int]]:
        limits: list[tuple[_Key, int]] = [(("email", email.strip().lower()), self.max_attempts)]
        if ip:
            limits.append((("ip", ip), self.ip_max_attempts))
        return limits

    def retry_after(self, email: str, ip: str | None) -> int | None:
        """Seconds before this e-mail / IP may try again, or ``None`` when not locked."""
        now = self._clock()
        remaining = 0.0
        with self._lock:
            for key, _ in self._limits(email, ip):
                bucket = self._buckets.get(key)
                if bucket is not None:
                    remaining = max(remaining, bucket.locked_until - now)
        return max(1, math.ceil(remaining)) if remaining > 0 else None

    def register_failure(self, email: str, ip: str | None) -> None:
        now = self._clock()
        cutoff = now - self.window_seconds
        with self._lock:
            if len(self._buckets) >= _SWEEP_THRESHOLD:
                self._sweep(now)
            for key, limit in self._limits(email, ip):
                bucket = self._buckets.setdefault(key, _Bucket())
                bucket.failures = [t for t in bucket.failures if t > cutoff]
                bucket.failures.append(now)
                if len(bucket.failures) >= limit:
                    bucket.locked_until = now + self.window_seconds
                    bucket.failures.clear()

    def register_success(self, email: str) -> None:
        """Forget the failures of this e-mail (the IP counter is kept on purpose)."""
        with self._lock:
            self._buckets.pop(("email", email.strip().lower()), None)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def _sweep(self, now: float) -> None:
        cutoff = now - self.window_seconds
        stale = [
            key
            for key, bucket in self._buckets.items()
            if bucket.locked_until <= now and all(t <= cutoff for t in bucket.failures)
        ]
        for key in stale:
            del self._buckets[key]


def too_many_attempts_error(retry_after: int) -> AppError:
    minutes = max(1, math.ceil(retry_after / 60))
    return AppError(
        429,
        "too_many_attempts",
        f"Trop de tentatives. Réessayez dans {minutes} minute(s).",
        details={"retry_after_seconds": retry_after},
        headers={"Retry-After": str(retry_after)},
    )


_limiter: LoginRateLimiter | None = None
_limiter_guard = threading.Lock()


def get_login_limiter() -> LoginRateLimiter:
    """The process-wide limiter, configured from the settings on first use."""
    global _limiter
    with _limiter_guard:
        if _limiter is None:
            settings = get_settings()
            _limiter = LoginRateLimiter(
                max_attempts=settings.login_max_attempts,
                window_seconds=settings.login_lockout_minutes * 60,
            )
        return _limiter


def reset_login_limiter() -> None:
    """Drop every counter; the settings are read again on next use (used by tests)."""
    global _limiter
    with _limiter_guard:
        _limiter = None
