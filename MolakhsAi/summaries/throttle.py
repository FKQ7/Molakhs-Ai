from __future__ import annotations

import time
from dataclasses import dataclass

from django.core.cache import cache


@dataclass
class ThrottleResult:
    allowed: bool
    remaining: int
    reset_in: float


class ThrottleError(Exception):
    """Raised when a user exceeds the configured rate limit."""


def throttle_action(user_id: int | None, scope: str, limit: int, window_seconds: int) -> ThrottleResult:
    """
    Increment the usage counter for a `(user, scope)` pair and return the state.
    Raises ThrottleError when the limit is exceeded.
    """
    if user_id is None:
        # Use a sentinel for anonymous callers
        user_id = 0

    cache_key = f"throttle:{scope}:{user_id}"
    now = time.time()
    count, reset = cache.get(cache_key, (0, now + window_seconds))

    if now > reset:
        count = 0
        reset = now + window_seconds

    count += 1
    cache.set(cache_key, (count, reset), timeout=window_seconds)

    remaining = max(limit - count, 0)
    result = ThrottleResult(allowed=count <= limit, remaining=remaining, reset_in=max(reset - now, 0))

    if not result.allowed:
        raise ThrottleError(f"Rate limit exceeded for {scope}")

    return result

