from collections import deque
from dataclasses import dataclass, field
import threading
import time
from typing import Callable
from exceptions import RateLimitExceededError


@dataclass
class LLMRateLimiter:
    """Thread-safe sliding-window rate limiter for LLM API calls."""

    max_calls: int = 30
    window_seconds: float = 60.0
    clock: Callable[[], float] = time.monotonic
    _timestamps: deque[float] = field(default_factory=deque, init=False, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.max_calls <= 0:
            raise ValueError("max_calls must be a positive integer.")
        if self.window_seconds <= 0:
            raise ValueError("window_seconds must be greater than zero.")

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._timestamps and self._timestamps[0] <= cutoff:
            self._timestamps.popleft()

    def check_and_record(self) -> None:
        """Check whether another LLM API call is permitted and record the hit.

        Raises `RateLimitExceededError` if `max_calls` have already been made within
        the current `window_seconds` window.
        """
        with self._lock:
            now = self.clock()
            self._prune(now)
            if len(self._timestamps) >= self.max_calls:
                retry_after = max(0.0, self.window_seconds - (now - self._timestamps[0]))
                raise RateLimitExceededError(
                    f"LLM API rate limit exceeded ({self.max_calls} calls per "
                    f"{self.window_seconds:.0f}s). Retry in {retry_after:.1f}s."
                )
            self._timestamps.append(now)

    def remaining_calls(self) -> int:
        """Return the number of calls still available in the current window."""
        with self._lock:
            self._prune(self.clock())
            return max(0, self.max_calls - len(self._timestamps))

    def reset(self) -> None:
        """Clear all recorded call timestamps."""
        with self._lock:
            self._timestamps.clear()

