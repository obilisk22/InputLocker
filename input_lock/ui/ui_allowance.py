"""Publish UI geometry and focus for hook thread allowance checks."""

from __future__ import annotations

import customtkinter as ctk

from input_lock.hooks import foreground
from input_lock.ui.flyout import FlyoutPanel
from input_lock.win32 import native as win32


class UiAllowanceUpdater:
    """Polls Tk window state on the main thread for hook-safe reads."""

    def __init__(self, root: ctk.CTk, flyout: FlyoutPanel, *, poll_ms: int = 50) -> None:
        self._root = root
        self._flyout = flyout
        self._poll_ms = poll_ms
        self._poll()

    def _poll(self) -> None:
        rects: list[tuple[int, int, int, int]] = []

        try:
            if self._root.winfo_exists():
                self._root.update_idletasks()
                rects.append(self._widget_rect(self._root))
        except Exception:
            pass

        window = self._flyout._window
        if window is not None:
            try:
                if window.winfo_exists() and window.winfo_viewable():
                    window.update_idletasks()
                    rects.append(self._widget_rect(window))
            except Exception:
                pass

        fg_own = foreground.is_own_process_window(win32.GetForegroundWindow())
        foreground.publish(foreground_is_own=fg_own, rects=rects)
        self._root.after(self._poll_ms, self._poll)

    @staticmethod
    def _widget_rect(widget: ctk.CTk | ctk.CTkToplevel) -> tuple[int, int, int, int]:
        x = widget.winfo_rootx()
        y = widget.winfo_rooty()
        w = max(widget.winfo_width(), 1)
        h = max(widget.winfo_height(), 1)
        return x, y, x + w, y + h
