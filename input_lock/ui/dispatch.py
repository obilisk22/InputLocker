"""Run callbacks on the Tk main thread from background threads."""

from __future__ import annotations

import queue
from collections.abc import Callable
from typing import Any

import customtkinter as ctk


class MainThreadDispatcher:
    """Thread-safe queue drained by the Tk event loop."""

    def __init__(self, root: ctk.CTk, *, poll_ms: int = 50) -> None:
        self._root = root
        self._poll_ms = poll_ms
        self._queue: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._poll()

    def run(self, callback: Callable[..., None], /, **kwargs: Any) -> None:
        """Schedule ``callback(**kwargs)`` on the main thread."""

        def _wrapped() -> None:
            callback(**kwargs)

        self._queue.put(_wrapped)

    def _poll(self) -> None:
        while True:
            try:
                callback = self._queue.get_nowait()
            except queue.Empty:
                break
            try:
                callback()
            except Exception:
                pass
        self._root.after(self._poll_ms, self._poll)
