"""Auto-unlock after a configured duration."""

from __future__ import annotations

import threading
from typing import Callable

DEFAULT_FAILSAFE_SECONDS = 3600  # 1 hour


class FailsafeTimer:
    """Unlocks inputs if lock has been active longer than the configured duration."""

    def __init__(
        self,
        duration_seconds: int,
        on_expire: Callable[[], None],
    ) -> None:
        self._duration = duration_seconds
        self._on_expire = on_expire
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    @property
    def duration_seconds(self) -> int:
        return self._duration

    def arm(self) -> None:
        with self._lock:
            self._cancel_timer_unlocked()
            self._timer = threading.Timer(self._duration, self._fire)
            self._timer.daemon = True
            self._timer.start()

    def disarm(self) -> None:
        with self._lock:
            self._cancel_timer_unlocked()

    def _cancel_timer_unlocked(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _fire(self) -> None:
        with self._lock:
            self._timer = None
        self._on_expire()
