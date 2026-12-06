"""In-memory sliding-window rate limiter and LAN client IP guard."""

from __future__ import annotations

import ipaddress
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter keyed by bucket + client IP."""

    def __init__(self) -> None:
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            queue = self._buckets[key]
            while queue and queue[0] < cutoff:
                queue.popleft()
            if len(queue) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait and try again.",
                )
            queue.append(now)


def get_client_ip(request: Request) -> str:
    """Extract direct peer IP address (never trust spoofed X-Forwarded-For on LAN)."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def is_local_or_lan_ip(ip_str: str) -> bool:
    """Return True if IP is loopback, private LAN, link-local, or FastAPI testclient."""
    if ip_str in {"testclient", "localhost", "127.0.0.1", "::1"}:
        return True
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return addr.is_loopback or addr.is_private or addr.is_link_local


def is_loopback_ip(ip_str: str) -> bool:
    """Return True only when request originates from the Windows host itself."""
    if ip_str in {"127.0.0.1", "::1", "localhost"}:
        return True
    try:
        return ipaddress.ip_address(ip_str).is_loopback
    except ValueError:
        return False
