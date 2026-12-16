"""A small in-memory rate limiter (per process, so fine for a single instance)."""
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException


class RateLimiter:
    def __init__(self, limit_and_window):
        self.limit, self.window = limit_and_window
        self._hits = defaultdict(deque)
        self._lock = Lock()

    def _recent(self, key, now):
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        return hits

    def check(self, key):
        """Raise 429 if the key has used up its allowance."""
        now = time.monotonic()
        with self._lock:
            if len(self._recent(key, now)) >= self.limit:
                raise HTTPException(429, "Too many requests. Please wait and try again.")

    def record(self, key):
        now = time.monotonic()
        with self._lock:
            self._recent(key, now).append(now)

    def hit(self, key):
        self.check(key)
        self.record(key)

    def reset(self, key):
        with self._lock:
            self._hits.pop(key, None)
