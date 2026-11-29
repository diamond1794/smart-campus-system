import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


class InMemoryRateLimiter:
    """Small single-process limiter; use Redis for multi-worker deployments."""

    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._checks = 0

    def check(self, key: str, maximum: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            self._checks += 1
            if self._checks % 256 == 0:
                expired_before = now - 3600
                for old_key, old_events in list(self._events.items()):
                    while old_events and old_events[0] <= expired_before:
                        old_events.popleft()
                    if not old_events:
                        self._events.pop(old_key, None)
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= maximum:
                retry_after = max(1, int(events[0] + window_seconds - now))
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Please wait and try again.",
                    headers={"Retry-After": str(retry_after)},
                )
            events.append(now)


limiter = InMemoryRateLimiter()


def request_identity(request: Request, value: str = "") -> str:
    client_ip = request.client.host if request.client else "unknown"
    return f"{client_ip}:{value.strip().lower()}"
