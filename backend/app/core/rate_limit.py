"""Simple in-memory sliding-window rate limiter.

Sufficient for a single-process deployment (dev / college demo).  For
multi-worker production deployments, back this with Redis.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import settings


class RateLimiter:
    def __init__(self, max_calls: int, window_seconds: int):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str) -> bool:
        """Return True if the key is within limits; records the call."""
        now = time.monotonic()
        window = self._hits[key]
        while window and now - window[0] > self.window_seconds:
            window.popleft()
        if len(window) >= self.max_calls:
            return False
        window.append(now)
        return True


# Auth endpoints are the abuse target (credential stuffing / brute force).
auth_limiter = RateLimiter(max_calls=20, window_seconds=300)


def enforce_auth_rate_limit(request: Request) -> None:
    """FastAPI dependency: 429 when an IP exceeds the auth rate limit."""
    client = request.client.host if request.client else "unknown"
    if settings.on_vercel:
        # Behind Vercel's proxy; it overwrites this header, so it can be trusted.
        client = request.headers.get("x-forwarded-for", client).split(",")[0].strip()
    if not auth_limiter.check(f"auth:{client}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please wait a few minutes and try again.",
        )