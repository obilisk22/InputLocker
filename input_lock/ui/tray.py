"""System tray icon and menu."""

from __future__ import annotations

import ctypes

import customtkinter as ctk
import pystray

from input_lock.app import InputLockService
from input_lock.ui.device_select import ensure_allowed_mouse_selected, show_message
from input_lock.ui.dispatch import MainThreadDispatcher
from input_lock.ui.flyout import FlyoutPanel
from input_lock.ui.icons import make_tray_icon
from input_lock.ui.ui_allowance import UiAllowanceUpdater


class TrayApp:
    """Runs InputLock from the system tray with a flyout toggle panel."""

    def __init__(self) -> None:
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self._root = ctk.CTk()
        self._root.withdraw()
        self._root.title("InputLock")
        self._set_process_identity()
        self._dispatch = MainThreadDispatcher(self._root)
        self._service = InputLockService(
            on_lock_state_changed=self._on_lock_state_changed,
            dispatch_to_main=self._dispatch.run,
        )

        self._flyout = FlyoutPanel(self._root, self._service, on_state_changed=self._schedule_icon_update)
        self._ui_allowance = UiAllowanceUpdater(self._root, self._flyout)
        self._icon = pystray.Icon(
            name="InputLock",
            icon=make_tray_icon(locked=False),
            title="InputLock — unlocked",
            menu=self._build_menu(),
            on_activate=self._on_tray_activate,
        )

    def run(self) -> None:
        """Start tray icon and tkinter event loop."""
        if not self._service.settings.has_allowed_mouse():
            settings = ensure_allowed_mouse_selected()
            if settings.has_allowed_mouse():
                self._service.reload_settings()

        self._icon.run_detached()
        self._root.protocol("WM_DELETE_WINDOW", self._quit)
        self._root.mainloop()
        self._service.shutdown()
        self._icon.stop()

    def _build_menu(self) -> pystray.Menu:
        return pystray.Menu(
            pystray.MenuItem("Open panel", self._open_panel, default=True),
            pystray.MenuItem("Re-detect mouse", self._redetect_mouse),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", self._exit),
        )

    def _on_tray_activate(self, icon: pystray.Icon) -> None:
        self._root.after(0, self._flyout.toggle)

    def _open_panel(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self._root.after(0, self._flyout.show)

    def _redetect_mouse(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        def _run() -> None:
            if self._service.locked:
                self._service.unlock()
            settings = ensure_allowed_mouse_selected(force=True)
            self._service.reload_settings()
            self._flyout.refresh()
            self._schedule_icon_update()
            if settings.has_allowed_mouse():
                show_message(
                    f"Using: {settings.allowed_mouse_friendly_name}",
                    "InputLock — mouse updated",
                )

        self._root.after(0, _run)

    def _exit(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self._root.after(0, self._quit)

    def _quit(self) -> None:
        self._flyout.force_hide()
        self._service.shutdown()
        self._icon.stop()
        self._root.quit()

    def _schedule_icon_update(self) -> None:
        self._root.after(50, self._update_icon)

    def _update_icon(self) -> None:
        if self._icon is None:
            return
        try:
            locked = self._service.locked
            self._icon.icon = make_tray_icon(locked=locked)
            self._icon.title = "InputLock — locked" if locked else "InputLock — unlocked"
        except Exception:
            pass

    def _on_lock_state_changed(self, *, failsafe: bool = False, mouse_unplugged: bool = False) -> None:
        self._schedule_icon_update()
        self._root.after(0, self._flyout.refresh)
        if failsafe:
            show_message(
                "Inputs were automatically unlocked after 1 hour.",
                "InputLock — failsafe",
            )
        elif mouse_unplugged:
            show_message(
                "USB mouse unplugged — inputs unlocked.",
                "InputLock — failsafe",
            )

    @staticmethod
    def _set_process_identity() -> None:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("InputLock.App.1.0")
        except Exception:
            pass
