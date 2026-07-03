"""Raw Input listener that replays allowed USB mouse events via SendInput."""

from __future__ import annotations

import ctypes
from collections.abc import Callable
from ctypes import wintypes

from input_lock.devices.discovery import get_device_name, is_pointer_device_present
from input_lock.win32 import native as win32


def _make_mouse_input(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> win32.INPUT:
    inp = win32.INPUT()
    inp.type = win32.INPUT_MOUSE
    inp.mi = win32.MOUSEINPUT(
        dx=dx,
        dy=dy,
        mouseData=data,
        dwFlags=flags,
        time=0,
        dwExtraInfo=win32.INPUTLOCK_MOUSE_TAG,
    )
    return inp


def _replay_raw_mouse(raw: win32.RAWMOUSE) -> None:
    inputs: list[win32.INPUT] = []

    if raw.usFlags == win32.MOUSE_MOVE_RELATIVE and (raw.lLastX or raw.lLastY):
        inputs.append(_make_mouse_input(win32.MOUSEEVENTF_MOVE, raw.lLastX, raw.lLastY))

    flag_map = (
        (win32.RI_MOUSE_LEFT_BUTTON_DOWN, win32.MOUSEEVENTF_LEFTDOWN),
        (win32.RI_MOUSE_LEFT_BUTTON_UP, win32.MOUSEEVENTF_LEFTUP),
        (win32.RI_MOUSE_RIGHT_BUTTON_DOWN, win32.MOUSEEVENTF_RIGHTDOWN),
        (win32.RI_MOUSE_RIGHT_BUTTON_UP, win32.MOUSEEVENTF_RIGHTUP),
        (win32.RI_MOUSE_MIDDLE_BUTTON_DOWN, win32.MOUSEEVENTF_MIDDLEDOWN),
        (win32.RI_MOUSE_MIDDLE_BUTTON_UP, win32.MOUSEEVENTF_MIDDLEUP),
    )
    for src, dst in flag_map:
        if raw.usButtonFlags & src:
            inputs.append(_make_mouse_input(dst))

    if raw.usButtonFlags & win32.RI_MOUSE_WHEEL:
        inputs.append(_make_mouse_input(win32.MOUSEEVENTF_WHEEL, data=raw.usButtonData))
    if raw.usButtonFlags & win32.RI_MOUSE_HWHEEL:
        inputs.append(_make_mouse_input(win32.MOUSEEVENTF_HWHEEL, data=raw.usButtonData))

    if not inputs:
        return

    arr = (win32.INPUT * len(inputs))(*inputs)
    win32.SendInput(len(inputs), arr, ctypes.sizeof(win32.INPUT))


class UsbMousePassthrough:
    """Receives Raw Input for one mouse device and replays it with SendInput."""

    WINDOW_CLASS = "InputLockRawInputWindow"

    def __init__(self) -> None:
        self._allowed_device_path: str | None = None
        self._allowed_handle: int | None = None
        self._active = False
        self._monitor_unplug = False
        self._hwnd: int | None = None
        self._wnd_proc = None  # prevent GC
        self._on_device_missing: Callable[[], None] | None = None

    @property
    def active(self) -> bool:
        return self._active

    def set_allowed_device(self, device_path: str | None) -> None:
        self._allowed_device_path = device_path
        self._allowed_handle = None

    def set_on_device_missing(self, callback: Callable[[], None] | None) -> None:
        self._on_device_missing = callback

    def set_monitor_unplug(self, enabled: bool) -> None:
        self._monitor_unplug = enabled

    def is_allowed_device_present(self) -> bool:
        if not self._allowed_device_path:
            return False
        self._allowed_handle = None
        return is_pointer_device_present(self._allowed_device_path)

    def _resolve_handle(self) -> int | None:
        if self._allowed_handle is not None:
            return self._allowed_handle
        if not self._allowed_device_path:
            return None

        count = wintypes.UINT(0)
        win32.GetRawInputDeviceList(None, ctypes.byref(count), ctypes.sizeof(win32.RAWINPUTDEVICELIST))
        if count.value == 0:
            return None

        devices = (win32.RAWINPUTDEVICELIST * count.value)()
        win32.GetRawInputDeviceList(
            devices, ctypes.byref(count), ctypes.sizeof(win32.RAWINPUTDEVICELIST)
        )

        for entry in devices:
            if entry.dwType != win32.RIM_TYPEMOUSE:
                continue
            path = get_device_name(entry.hDevice)
            if path and path.lower() == self._allowed_device_path.lower():
                self._allowed_handle = entry.hDevice
                return self._allowed_handle
        return None

    def create_window(self) -> int:
        if self._hwnd is not None:
            return self._hwnd

        @win32.WNDPROC
        def _wnd_proc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
            if msg == win32.WM_INPUT and self._active:
                self._handle_raw_input(lparam)
            elif msg == win32.WM_INPUTDEVICECHANGE and self._active and self._monitor_unplug:
                if wparam == win32.GIM_INPUTREMOVE:
                    win32.PostMessageW(hwnd, win32.WM_APP_CHECK_MOUSE, 0, 0)
            elif msg == win32.WM_APP_CHECK_MOUSE:
                self._check_device_missing()
            return win32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wnd_proc = _wnd_proc

        wc = win32.WNDCLASSW()
        wc.lpfnWndProc = self._wnd_proc
        wc.hInstance = win32.GetModuleHandleW(None)
        wc.lpszClassName = self.WINDOW_CLASS
        win32.RegisterClassW(ctypes.byref(wc))

        hwnd = win32.CreateWindowExW(
            0,
            self.WINDOW_CLASS,
            self.WINDOW_CLASS,
            0,
            0, 0, 0, 0,
            None,
            None,
            wc.hInstance,
            None,
        )
        if not hwnd:
            raise OSError("CreateWindowExW failed for Raw Input listener")
        self._hwnd = hwnd
        self._register_raw_input(hwnd)
        return hwnd

    def destroy_window(self) -> None:
        if self._hwnd is not None:
            win32.DestroyWindow(self._hwnd)
            self._hwnd = None

    def set_active(self, active: bool) -> None:
        self._active = active
        if active:
            self._allowed_handle = None
            self._resolve_handle()
        else:
            self._monitor_unplug = False

    def _check_device_missing(self) -> None:
        if not self._active or not self._monitor_unplug:
            return
        if self.is_allowed_device_present():
            return
        if self._on_device_missing is not None:
            self._on_device_missing()

    def _register_raw_input(self, hwnd: int) -> None:
        rid = win32.RAWINPUTDEVICE()
        rid.usUsagePage = 0x01
        rid.usUsage = 0x02
        rid.dwFlags = win32.RIDEV_INPUTSINK
        rid.hwndTarget = hwnd
        if not win32.RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(rid)):
            raise OSError("RegisterRawInputDevices failed")

    def _handle_raw_input(self, lparam: int) -> None:
        size = wintypes.UINT(0)
        win32.GetRawInputData(
            lparam, win32.RID_INPUT, None, ctypes.byref(size), ctypes.sizeof(win32.RAWINPUTHEADER)
        )
        if size.value == 0:
            return

        buffer = (ctypes.c_byte * size.value)()
        win32.GetRawInputData(
            lparam,
            win32.RID_INPUT,
            buffer,
            ctypes.byref(size),
            ctypes.sizeof(win32.RAWINPUTHEADER),
        )
        raw = ctypes.cast(buffer, ctypes.POINTER(win32.RAWINPUT)).contents
        if raw.header.dwType != win32.RIM_TYPEMOUSE:
            return

        if not self._allowed_device_path:
            return

        device_path = get_device_name(raw.header.hDevice)
        if not device_path or device_path.lower() != self._allowed_device_path.lower():
            return

        _replay_raw_mouse(raw.mouse)
