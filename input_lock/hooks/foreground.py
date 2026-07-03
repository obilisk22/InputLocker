"""Thread-safe UI allowance cache for hook callbacks.

Hook procs must not call Win32 APIs that send messages to other threads
(e.g. WindowFromPoint, GetForegroundWindow). Those are polled on the Tk
main thread and published here for lock-free reads from the hook thread.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from ctypes import wintypes

import ctypes

from input_lock.win32 import native as win32


@dataclass
class _AllowanceState:
    foreground_is_own: bool = False
    rects: list[tuple[int, int, int, int]] = field(default_factory=list)


_lock = threading.Lock()
_state = _AllowanceState()


def is_own_process_window(hwnd: int) -> bool:
    """Check whether ``hwnd`` belongs to this process (main thread only)."""
    if not hwnd:
        return False
    pid = wintypes.DWORD()
    win32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value == os.getpid()


def is_foreground_own_process() -> bool:
    """Called from the hook thread — must not call Win32."""
    with _lock:
        return _state.foreground_is_own


def is_point_over_own_window(x: int, y: int) -> bool:
    """Called from the hook thread — must not call Win32."""
    with _lock:
        for left, top, right, bottom in _state.rects:
            if left <= x < right and top <= y < bottom:
                return True
        return False


def publish(*, foreground_is_own: bool, rects: list[tuple[int, int, int, int]]) -> None:
    """Update cached allowance (Tk main thread only)."""
    with _lock:
        _state.foreground_is_own = foreground_is_own
        _state.rects = list(rects)
