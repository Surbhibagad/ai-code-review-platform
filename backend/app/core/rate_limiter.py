"""In-memory per-IP sliding-window rate limiter for API abuse protection."""

import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindowRateLimiter:
    """Thread-safe fixed-horizon sliding-window rate limiter (O(1) amortized)."""

    def __init__(self, *, max_requests: int, window_seconds: float = 60.0) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow_request(self, client_key: str) -> tuple[bool, int]:
        """Check and record a request; returns `(allowed, retry_after_seconds)`."""
        now = time.monotonic()
        cutoff = now - self._window_seconds

        with self._lock:
            bucket = self._buckets[client_key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self._max_requests:
                oldest = bucket[0]
                retry_after = max(1, int(self._window_seconds - (now - oldest)) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0
