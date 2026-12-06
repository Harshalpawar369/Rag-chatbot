"""Sliding-window rate limiter.

In-memory = correct for a single process. For several workers/pods swap the
`allow` body for a Redis INCR/EXPIRE (the interface stays the same).
"""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import settings


class SlidingWindowLimiter:
    def __init__(self, limit: int, window: int = 60):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        q = self._hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True

    def reset(self) -> None:
        self._hits.clear()


auth_limiter = SlidingWindowLimiter(settings.AUTH_RATE_LIMIT)
chat_limiter = SlidingWindowLimiter(settings.CHAT_RATE_LIMIT)


async def auth_rate_limit(request: Request) -> None:
    # Behind a proxy, run uvicorn with --proxy-headers so client.host is the real IP.
    ip = request.client.host if request.client else "unknown"
    if not auth_limiter.allow(ip):
        raise HTTPException(429, "Too many attempts. Try again in a minute.",
                            headers={"Retry-After": str(auth_limiter.window)})
