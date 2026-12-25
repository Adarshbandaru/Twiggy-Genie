"""Lightweight sliding-window in-process rate limiter for sensitive auth/approval endpoints."""

from __future__ import annotations

from collections import deque
from threading import Lock
import time

from fastapi import HTTPException, status

_lock = Lock()
_buckets: dict[str, deque[float]] = {}


def check_rate_limit(key: str, *, limit: int, window_seconds: int = 60) -> None:
    """Enforce at most `limit` calls per `window_seconds` for `key`."""
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        dq = _buckets.get(key)
        if dq is None:
            dq = deque()
            _buckets[key] = dq
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Too many requests; please retry shortly",
                        "details": {},
                    }
                },
            )
        dq.append(now)


def reset_rate_limits() -> None:
    """Reset in-process rate limiter buckets (used by tests)."""
    with _lock:
        _buckets.clear()
