from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from functools import wraps
from flask import current_app, jsonify, request


class InMemoryRateLimiter:
    """Thread/greenlet-safe sliding-window rate limiter with zero external Redis dependency."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_sec: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_sec
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_sec - (now - q[0])))
                return (False, retry_after)
            q.append(now)
            return (True, 0)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = InMemoryRateLimiter()


def limit_requests(limit: int, window_sec: int, scope: str = "default"):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_app.config.get("TESTING"):
                return fn(*args, **kwargs)
            ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
            key = f"{scope}:{ip}"
            allowed, retry_after = rate_limiter.allow(key, limit=limit, window_sec=window_sec)
            if not allowed:
                return (
                    jsonify({"error": "Rate limit exceeded. Please wait before retrying.", "retry_after_sec": retry_after}),
                    429,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
