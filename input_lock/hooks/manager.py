"""Dedicated hook thread with Win32 message pump."""

from __future__ import annotations

import ctypes
import threading
from collections.abc import Callable
from ctypes import wintypes

from input_lock.hooks.keyboard_hook import KeyboardHook
from input_lock.hooks.mouse_hook import MouseHook
from input_lock.passthrough.usb_mouse import UsbMousePassthrough
from input_lock.safety.shutdown import ShutdownWindow
from input_lock.win32 import native as win32


class HookManager:
    """Installs low-level hooks and USB mouse passthrough on a dedicated thread."""

    UNLOCK_WAIT_SECONDS = 2.0

    def __init__(self) -> None:
        self._keyboard = KeyboardHook()
        self._mouse = MouseHook()
        self._passthrough = UsbMousePassthrough()
        self._shutdown_window: ShutdownWindow | None = None
        self._shutdown_callback: Callable[[], None] | None = None
        self._mouse_unplug_callback: Callable[[], None] | None = None
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._ready = threading.Event()
        self._unlock_done = threading.Event()
        self._start_error: Exception | None = None
        self._locked = False

    @property
    def locked(self) -> bool:
        return self._locked

    def set_allowed_device(self, device_path: str | None) -> None:
        self._passthrough.set_allowed_device(device_path)

    def set_shutdown_callback(self, callback: Callable[[], None] | None) -> None:
        self._shutdown_callback = callback

    def set_mouse_unplug_callback(self, callback: Callable[[], None] | None) -> None:
        self._mouse_unplug_callback = callback
        self._passthrough.set_on_device_missing(callback)

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="InputLockHooks", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=5.0):
            raise TimeoutError("Hook thread failed to start within 5 seconds")
        if self._start_error is not None:
            raise self._start_error

    def stop(self) -> None:
        self.unlock()
        if self._thread_id is not None:
            win32.PostThreadMessageW(self._thread_id, win32.WM_QUIT, 0, 0)
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None
        self._thread_id = None
        self._ready.clear()
        self._locked = False

    def unlock(self) -> None:
        if self._thread_id is None or threading.get_ident() == self._thread_id:
            self._apply_unlock()
            return

        self._unlock_done.clear()
        if not win32.PostThreadMessageW(self._thread_id, win32.WM_APP_UNLOCK, 0, 0):
            self._apply_unlock()
            return

        if not self._unlock_done.wait(timeout=self.UNLOCK_WAIT_SECONDS):
            self._apply_unlock()

    def force_unlock(self) -> None:
        if self._thread_id is None or threading.get_ident() == self._thread_id:
            self._apply_unlock()
            return
        self._unlock_done.clear()
        if not win32.PostThreadMessageW(self._thread_id, win32.WM_APP_UNLOCK, 0, 0):
            self._apply_unlock()
            return
        if not self._unlock_done.wait(timeout=self.UNLOCK_WAIT_SECONDS):
            self._apply_unlock()

    def lock(self) -> None:
        self.start()
        self._keyboard.set_active(True)
        self._mouse.set_active(True)
        self._passthrough.set_active(True)
        self._locked = True
        self._passthrough.set_monitor_unplug(True)

    def _apply_unlock(self) -> None:
        self._passthrough.set_monitor_unplug(False)
        self._keyboard.set_active(False)
        self._mouse.set_active(False)
        self._passthrough.set_active(False)
        self._locked = False

    def _run(self) -> None:
        try:
            self._thread_id = win32.GetCurrentThreadId()
            self._passthrough.create_window()
            if self._shutdown_callback is not None:
                self._shutdown_window = ShutdownWindow(self._shutdown_callback)
                self._shutdown_window.create()
            self._keyboard.install()
            self._mouse.install()
            self._ready.set()

            msg = win32.MSG()
            while win32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == win32.WM_APP_UNLOCK:
                    self._apply_unlock()
                    self._unlock_done.set()
                    continue
                win32.TranslateMessage(ctypes.byref(msg))
                win32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:
            self._start_error = exc
            self._ready.set()
        finally:
            self._keyboard.uninstall()
            self._mouse.uninstall()
            self._passthrough.destroy_window()
            if self._shutdown_window is not None:
                self._shutdown_window.destroy()
                self._shutdown_window = None
