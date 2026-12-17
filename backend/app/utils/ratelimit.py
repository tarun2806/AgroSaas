"""Tiny in-memory sliding-window rate limiter (single-process).

Suitable for the current single-instance deployment. For multi-worker or
multi-instance deployments this must be replaced with a shared store
(e.g. Redis) — same pattern already used by the ML API.
"""
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, limit: int, window: int):
        self.limit = limit
        self.window = window
        self._hits = defaultdict(deque)

    def allow(self, key: str) -> bool:
        """Record a hit for `key`; return False when over the limit."""
        now = time.time()
        q = self._hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True
