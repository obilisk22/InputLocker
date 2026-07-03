"""Hidden window that receives Windows shutdown / logoff messages."""

from __future__ import annotations

import ctypes
from typing import Callable

from input_lock.win32 import native as win32


class ShutdownWindow:
    """Top-level hidden window for WM_QUERYENDSESSION / WM_ENDSESSION."""

    WINDOW_CLASS = "InputLockShutdownWindow"

    def __init__(self, on_shutdown: Callable[[], None]) -> None:
        self._on_shutdown = on_shutdown
        self._hwnd: int | None = None
        self._wnd_proc = None  # prevent GC

    @property
    def hwnd(self) -> int | None:
        return self._hwnd

    def create(self) -> int:
        if self._hwnd is not None:
            return self._hwnd

        @win32.WNDPROC
        def _wnd_proc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
            if msg == win32.WM_QUERYENDSESSION:
                self._on_shutdown()
                return 1  # TRUE — allow shutdown to proceed
            if msg == win32.WM_ENDSESSION and wparam:
                self._on_shutdown()
            return win32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wnd_proc = _wnd_proc

        instance = win32.GetModuleHandleW(None)
        wc = win32.WNDCLASSW()
        wc.lpfnWndProc = self._wnd_proc
        wc.hInstance = instance
        wc.lpszClassName = self.WINDOW_CLASS
        win32.RegisterClassW(ctypes.byref(wc))

        hwnd = win32.CreateWindowExW(
            win32.WS_EX_TOOLWINDOW | win32.WS_EX_NOACTIVATE,
            self.WINDOW_CLASS,
            self.WINDOW_CLASS,
            0,
            0,
            0,
            0,
            0,
            None,
            None,
            instance,
            None,
        )
        if not hwnd:
            raise OSError("CreateWindowExW failed for shutdown listener")
        self._hwnd = hwnd
        return hwnd

    def destroy(self) -> None:
        if self._hwnd is not None:
            win32.DestroyWindow(self._hwnd)
            self._hwnd = None
