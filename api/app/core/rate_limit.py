"""In-process fixed-window rate limiter.

Redis is explicitly out of scope for this build (see PROJECT_BRIEF.md §9), so
limits are per-process and reset if the process restarts. Good enough for a
single-instance deployment; would move to Redis behind a load balancer.
"""

import threading
import time


class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[float, int]] = {}

    def check(self, key: str, *, limit: int, window_seconds: int) -> bool:
        """Returns True if the call under `key` is allowed, False if it
        should be rejected. Every call (allowed or not) counts against the
        window."""
        now = time.monotonic()
        with self._lock:
            window_start, count = self._buckets.get(key, (now, 0))
            if now - window_start >= window_seconds:
                window_start, count = now, 0
            count += 1
            self._buckets[key] = (window_start, count)
            return count <= limit


login_ip_limiter = RateLimiter()
login_email_limiter = RateLimiter()
lead_submission_limiter = RateLimiter()
