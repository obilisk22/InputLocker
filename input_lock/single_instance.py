"""Ensure only one InputLock process runs at a time."""

from __future__ import annotations

import atexit
from dataclasses import dataclass

from input_lock.win32.native import (
    ERROR_ALREADY_EXISTS,
    CloseHandle,
    CreateMutexW,
    GetLastError,
)

MUTEX_NAME = "Global\\InputLockSingleInstance"


@dataclass
class SingleInstanceGuard:
    """Named mutex guard; release on exit."""

    _handle: int | None = None

    def acquire(self) -> bool:
        """Return True if this process owns the single-instance lock."""
        handle = CreateMutexW(None, False, MUTEX_NAME)
        if not handle:
            raise OSError("CreateMutexW failed")

        already_running = GetLastError() == ERROR_ALREADY_EXISTS
        if already_running:
            CloseHandle(handle)
            return False

        self._handle = handle
        atexit.register(self.release)
        return True

    def release(self) -> None:
        if self._handle is not None:
            CloseHandle(self._handle)
            self._handle = None
