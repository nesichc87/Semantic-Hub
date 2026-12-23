"""Limit of failed logins, counted in memory (one API process, ADR-005).

Failures are counted per username and per client address within a time
window. Counters are lost on restart; behind a proxy, all clients share
the proxy's address unless uvicorn trusts the proxy (FORWARDED_ALLOW_IPS,
see docs/development.md).
"""

import threading
import time
from collections import deque
from collections.abc import Callable


MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


class LoginRateLimiter:

    def __init__(
        self,
        max_failures: int = MAX_FAILURES,
        window_seconds: float = WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._max_failures = max_failures
        self._window = window_seconds
        self._clock = clock
        self._failures: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()

    def is_blocked(self, username: str, address: str) -> bool:
        with self._lock:
            return any(
                self._count(key) >= self._max_failures for key in _keys(username, address)
            )

    def record_failure(self, username: str, address: str) -> None:
        now = self._clock()
        with self._lock:
            for key in _keys(username, address):
                self._failures.setdefault(key, deque()).append(now)

    def record_success(self, username: str) -> None:
        """Reset the counter of the username; the address keeps its counter."""
        with self._lock:
            self._failures.pop(("user", username), None)

    def _count(self, key: tuple[str, str]) -> int:
        entries = self._failures.get(key)
        if not entries:
            return 0
        cutoff = self._clock() - self._window
        while entries and entries[0] <= cutoff:
            entries.popleft()
        if not entries:
            del self._failures[key]
        return len(entries)


def _keys(username: str, address: str) -> tuple[tuple[str, str], tuple[str, str]]:
    return ("user", username), ("address", address)