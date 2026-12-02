"""In-memory fixed-window rate limiter (single instance; shared limiter is Planned)."""

from __future__ import annotations

import threading
import time


class FixedWindowRateLimiter:
    def __init__(self, window_seconds: float = 60.0) -> None:
        self.window = window_seconds
        self._buckets: dict[str, tuple[float, int]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int) -> bool:
        now = time.monotonic()
        with self._lock:
            start, count = self._buckets.get(key, (now, 0))
            if now - start >= self.window:
                start, count = now, 0
            if count >= limit:
                self._buckets[key] = (start, count)
                return False
            self._buckets[key] = (start, count + 1)
            if len(self._buckets) > 50_000:  # bound memory
                self._buckets = {k: v for k, v in self._buckets.items() if now - v[0] < self.window}
            return True
