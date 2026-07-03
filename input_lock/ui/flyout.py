"""Small flyout panel with lock toggle."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from input_lock.app import InputLockService
from input_lock.ui.device_select import ensure_allowed_mouse_selected, show_message
from input_lock.win32 import native as win32


class FlyoutPanel:
    """Borderless popup opened from the tray icon."""

    WIDTH = 300
    HEIGHT = 130
    MARGIN = 10
    TOPMOST_INTERVAL_MS = 1500

    def __init__(
        self,
        root: ctk.CTk,
        service: InputLockService,
        on_state_changed: Callable[[], None],
    ) -> None:
        self._root = root
        self._service = service
        self._on_state_changed = on_state_changed
        self._window: ctk.CTkToplevel | None = None
        self._frame: ctk.CTkFrame | None = None
        self._switch: ctk.CTkSwitch | None = None
        self._status_label: ctk.CTkLabel | None = None
        self._mouse_label: ctk.CTkLabel | None = None
        self._syncing = False
        self._topmost_job: str | None = None
        self._topmost_generation = 0

    @property
    def visible(self) -> bool:
        return self._window is not None and self._window.winfo_viewable()

    def toggle(self) -> None:
        if self._service.locked:
            self.show()
            return
        if self.visible:
            self.hide()
        else:
            self.show()

    def show(self) -> None:
        self._ensure_window()
        assert self._window is not None
        self.refresh()
        self._position()
        self._window.deiconify()
        self._window.lift()
        self._apply_topmost()
        self._window.focus_force()

    def force_hide(self) -> None:
        """Hide the panel regardless of lock state (used on app exit)."""
        self._stop_topmost_guard()
        if self._window is not None:
            self._window.withdraw()

    def hide(self) -> None:
        if self._service.locked:
            return
        self._stop_topmost_guard()
        if self._window is not None:
            self._window.withdraw()

    def refresh(self) -> None:
        self._ensure_window()
        self._sync_switch()
        self._update_labels()
        self._update_frame_style()

    def _ensure_window(self) -> None:
        if self._window is not None:
            return

        window = ctk.CTkToplevel(self._root)
        window.title("InputLock")
        window.geometry(f"{self.WIDTH}x{self.HEIGHT}")
        window.resizable(False, False)
        window.withdraw()
        window.overrideredirect(True)
        window.protocol("WM_DELETE_WINDOW", self.hide)

        frame = ctk.CTkFrame(window, corner_radius=10)
        frame.pack(fill="both", expand=True)

        ctk.CTkLabel(
            frame,
            text="Keyboard & Trackpad",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))

        self._switch = ctk.CTkSwitch(
            frame,
            text="Lock inputs",
            command=self._on_toggle,
            onvalue="on",
            offvalue="off",
        )
        self._switch.pack(anchor="w", padx=16, pady=6)

        self._status_label = ctk.CTkLabel(frame, text="", text_color="gray")
        self._status_label.pack(anchor="w", padx=16, pady=(0, 2))

        self._mouse_label = ctk.CTkLabel(frame, text="", text_color="gray", wraplength=self.WIDTH - 32)
        self._mouse_label.pack(anchor="w", padx=16, pady=(0, 12))

        self._frame = frame
        self._window = window

    def _position(self) -> None:
        """Place near the tray when unlocked; pin to bottom-right when locked."""
        if self._service.locked:
            self._position_bottom_right()
        else:
            self._position_near_tray()

    def _position_bottom_right(self) -> None:
        """Anchor the panel to the bottom-right corner, just above the taskbar."""
        assert self._window is not None
        self._window.update_idletasks()

        width = self.WIDTH
        height = self.HEIGHT
        margin = self.MARGIN
        taskbar = win32.get_taskbar_info()
        screen_w = self._window.winfo_screenwidth()
        screen_h = self._window.winfo_screenheight()

        if taskbar is not None:
            if taskbar.edge == win32.ABE_BOTTOM:
                x = taskbar.right - width - margin
                y = taskbar.top - height - margin
            elif taskbar.edge == win32.ABE_TOP:
                x = taskbar.right - width - margin
                y = taskbar.bottom + margin
            elif taskbar.edge == win32.ABE_RIGHT:
                x = taskbar.left - width - margin
                y = taskbar.bottom - height - margin
            else:  # ABE_LEFT
                x = taskbar.right + margin
                y = taskbar.bottom - height - margin
        else:
            x = screen_w - width - margin
            y = screen_h - height - margin - 48

        x = max(margin, min(x, screen_w - width - margin))
        y = max(margin, min(y, screen_h - height - margin))
        self._window.geometry(f"+{x}+{y}")

    def _position_near_tray(self) -> None:
        """Place the panel to the left of the tray icon click, above the taskbar."""
        assert self._window is not None
        self._window.update_idletasks()

        width = self.WIDTH
        height = self.HEIGHT
        margin = self.MARGIN

        cursor_x, cursor_y = win32.get_cursor_pos()
        taskbar = win32.get_taskbar_info()

        if taskbar is not None:
            if taskbar.edge == win32.ABE_BOTTOM:
                x = cursor_x - width - margin
                y = taskbar.top - height - margin
            elif taskbar.edge == win32.ABE_TOP:
                x = cursor_x - width - margin
                y = taskbar.bottom + margin
            elif taskbar.edge == win32.ABE_RIGHT:
                x = taskbar.left - width - margin
                y = cursor_y - height // 2
            else:  # ABE_LEFT
                x = taskbar.right + margin
                y = cursor_y - height // 2
        else:
            x = cursor_x - width - margin
            y = cursor_y - height - margin

        screen_w = self._window.winfo_screenwidth()
        screen_h = self._window.winfo_screenheight()
        x = max(margin, min(x, screen_w - width - margin))
        y = max(margin, min(y, screen_h - height - margin))

        self._window.geometry(f"+{x}+{y}")

    def _apply_topmost(self) -> None:
        assert self._window is not None
        pinned = self._service.locked
        self._window.attributes("-topmost", pinned)
        if pinned:
            self._start_topmost_guard()
        else:
            self._stop_topmost_guard()

    def _start_topmost_guard(self) -> None:
        self._stop_topmost_guard()
        if self._window is None or not self._service.locked:
            return

        generation = self._topmost_generation

        def _keep_on_top() -> None:
            if (
                self._window is None
                or not self._service.locked
                or not self.visible
                or generation != self._topmost_generation
            ):
                self._topmost_job = None
                return
            self._window.attributes("-topmost", True)
            self._window.lift()
            self._topmost_job = self._window.after(self.TOPMOST_INTERVAL_MS, _keep_on_top)

        _keep_on_top()

    def _stop_topmost_guard(self) -> None:
        self._topmost_generation += 1
        if self._window is not None and self._topmost_job is not None:
            try:
                self._window.after_cancel(self._topmost_job)
            except Exception:
                pass
        self._topmost_job = None

    def _update_frame_style(self) -> None:
        if self._frame is None:
            return
        if self._service.locked:
            self._frame.configure(border_width=2, border_color="#E07050")
        else:
            self._frame.configure(border_width=0)

    def _sync_switch(self) -> None:
        if self._switch is None:
            return
        self._syncing = True
        if self._service.locked:
            self._switch.select()
        else:
            self._switch.deselect()
        self._syncing = False

    def _update_labels(self) -> None:
        if self._status_label is None or self._mouse_label is None:
            return

        if self._service.locked:
            self._status_label.configure(text="Locked — USB mouse active", text_color="#E07050")
        else:
            self._status_label.configure(text="Unlocked — all inputs active", text_color="#55AA66")

        name = self._service.settings.allowed_mouse_friendly_name
        if name:
            self._mouse_label.configure(text=f"Allowed mouse: {name}")
        else:
            self._mouse_label.configure(text="No mouse configured — lock will prompt for selection")

    def _on_toggle(self) -> None:
        if self._syncing or self._switch is None:
            return

        want_lock = self._switch.get() == "on"

        if want_lock:
            if not self._service.settings.has_allowed_mouse():
                settings = ensure_allowed_mouse_selected()
                if not settings.has_allowed_mouse():
                    self._sync_switch()
                    return
                self._service.reload_settings()
            self._root.after(1, self._deferred_lock)
            return

        self._root.after(1, self._deferred_unlock)
        self._root.after(5000, self._verify_unlock_completed)

    def _deferred_unlock(self) -> None:
        self._service.unlock()
        self._stop_topmost_guard()
        if self._service.locked:
            self._service.force_unlock()
        self._root.after(50, self._finish_unlock_ui)

    def _verify_unlock_completed(self) -> None:
        if self._service.locked:
            self._service.force_unlock()

    def _deferred_lock(self) -> None:
        try:
            self._service.lock()
        except Exception as exc:
            self._sync_switch()
            show_message(str(exc), "InputLock")
            return
        self._root.after(10, self._finish_lock_ui)

    def _finish_lock_ui(self) -> None:
        self._position_bottom_right()
        if self._window is not None:
            self._window.deiconify()
            self._window.lift()
        self._update_labels()
        self._update_frame_style()
        self._apply_topmost()
        self._schedule_state_changed()

    def _finish_unlock_ui(self) -> None:
        if self._window is not None:
            self._window.attributes("-topmost", False)
        self._update_labels()
        self._update_frame_style()
        self._schedule_state_changed()

    def _schedule_state_changed(self) -> None:
        delay = 50 if not self._service.locked else 0
        self._root.after(delay, self._on_state_changed)
