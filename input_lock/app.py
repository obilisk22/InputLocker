"""InputLock service — orchestrates lock/unlock lifecycle."""

from __future__ import annotations

import atexit
import threading
from collections.abc import Callable
from typing import Any

from input_lock.devices.discovery import is_pointer_device_present
from input_lock.hooks.manager import HookManager
from input_lock.safety.failsafe import DEFAULT_FAILSAFE_SECONDS, FailsafeTimer
from input_lock.settings import Settings, load_settings


class InputLockService:
    """Coordinates hooks, failsafe timer, and persisted mouse selection."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        on_lock_state_changed: Callable[..., None] | None = None,
        dispatch_to_main: Callable[[Callable[..., None], Any], None] | None = None,
        failsafe_seconds: int = DEFAULT_FAILSAFE_SECONDS,
    ) -> None:
        self._settings = settings or load_settings()
        self._on_lock_state_changed = on_lock_state_changed
        self._dispatch_to_main = dispatch_to_main
        self._state_lock = threading.Lock()
        self._shut_down = False
        self._hooks = HookManager()
        self._hooks.set_allowed_device(self._settings.allowed_mouse_device_path)
        self._hooks.set_shutdown_callback(self._on_shutdown)
        self._hooks.set_mouse_unplug_callback(self._on_mouse_unplugged)
        self._failsafe = FailsafeTimer(failsafe_seconds, self._on_failsafe_expired)
        atexit.register(self.shutdown)

    @property
    def locked(self) -> bool:
        return self._hooks.locked

    @property
    def settings(self) -> Settings:
        return self._settings

    @property
    def failsafe_seconds(self) -> int:
        return self._failsafe.duration_seconds

    def reload_settings(self) -> None:
        self._settings = load_settings()
        self._hooks.set_allowed_device(self._settings.allowed_mouse_device_path)

    def lock(self) -> None:
        if not self._settings.has_allowed_mouse():
            raise RuntimeError("No allowed mouse configured. Run device selection first.")
        path = self._settings.allowed_mouse_device_path
        assert path is not None
        if not is_pointer_device_present(path):
            raise RuntimeError("Allowed USB mouse is not connected.")
        self._hooks.set_allowed_device(path)
        self._hooks.lock()
        self._failsafe.arm()

    def unlock(self) -> None:
        self._hooks.unlock()
        self._failsafe.disarm()

    def force_unlock(self) -> None:
        """Last-resort unlock used by hang watchdogs."""
        self._hooks.force_unlock()
        self._failsafe.disarm()

    def shutdown(self) -> None:
        with self._state_lock:
            if self._shut_down:
                return
            self._shut_down = True
        self._failsafe.disarm()
        self.unlock()
        self._hooks.stop()

    def _notify_lock_state_changed(self, **kwargs: Any) -> None:
        if self._on_lock_state_changed is None:
            return
        if self._dispatch_to_main is not None:
            self._dispatch_to_main(self._on_lock_state_changed, **kwargs)
        else:
            self._on_lock_state_changed(**kwargs)

    def _on_shutdown(self) -> None:
        """Called on Windows shutdown/logoff — release hooks before exit."""
        self.unlock()

    def _on_failsafe_expired(self) -> None:
        if not self.locked:
            return
        self.unlock()
        self._notify_lock_state_changed(failsafe=True)

    def _on_mouse_unplugged(self) -> None:
        """Called from hook thread when the allowed USB mouse is unplugged."""
        if not self.locked:
            return
        self.unlock()
        self._notify_lock_state_changed(mouse_unplugged=True)
