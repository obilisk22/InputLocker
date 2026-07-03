"""WH_KEYBOARD_LL low-level keyboard hook."""

from __future__ import annotations

from input_lock.hooks.foreground import is_foreground_own_process
from input_lock.win32 import native as win32


class KeyboardHook:
    """Blocks keyboard events when active, except for InputLock's own UI."""

    def __init__(self) -> None:
        self._handle: int | None = None
        self._proc = None  # prevent GC
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def install(self) -> None:
        if self._handle is not None:
            return

        @win32.HOOKPROC
        def _proc(code: int, wparam: int, lparam: int) -> int:
            if code == win32.HC_ACTION and self._active:
                if is_foreground_own_process():
                    return win32.CallNextHookEx(self._handle, code, wparam, lparam)
                return 1
            return win32.CallNextHookEx(self._handle, code, wparam, lparam)

        self._proc = _proc
        module = win32.GetModuleHandleW(None)
        handle = win32.SetWindowsHookExW(win32.WH_KEYBOARD_LL, self._proc, module, 0)
        if not handle:
            raise OSError("SetWindowsHookExW(WH_KEYBOARD_LL) failed")
        self._handle = handle

    def uninstall(self) -> None:
        if self._handle is not None:
            win32.UnhookWindowsHookEx(self._handle)
            self._handle = None
        self._proc = None
        self._active = False

    def set_active(self, active: bool) -> None:
        self._active = active
