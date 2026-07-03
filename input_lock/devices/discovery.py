"""Enumerate HID pointer devices via Raw Input and SetupAPI."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from ctypes import wintypes

from input_lock.win32 import native as win32


def get_device_name(handle: int) -> str | None:
    size = wintypes.UINT(0)
    win32.GetRawInputDeviceInfoW(handle, win32.RIDI_DEVICENAME, None, ctypes.byref(size))
    if size.value == 0:
        return None

    buf = (wintypes.WCHAR * size.value)()
    result = win32.GetRawInputDeviceInfoW(
        handle, win32.RIDI_DEVICENAME, buf, ctypes.byref(size)
    )
    if result == wintypes.UINT(-1).value:
        return None
    return buf.value


def is_pointer_device_present(device_path: str) -> bool:
    """Return True if a mouse-class Raw Input device with this path is connected."""
    if not device_path:
        return False

    target = device_path.lower()
    count = wintypes.UINT(0)
    win32.GetRawInputDeviceList(None, ctypes.byref(count), ctypes.sizeof(win32.RAWINPUTDEVICELIST))
    if count.value == 0:
        return False

    devices = (win32.RAWINPUTDEVICELIST * count.value)()
    win32.GetRawInputDeviceList(
        devices, ctypes.byref(count), ctypes.sizeof(win32.RAWINPUTDEVICELIST)
    )

    for entry in devices:
        if entry.dwType != win32.RIM_TYPEMOUSE:
            continue
        path = get_device_name(entry.hDevice)
        if path and path.lower() == target:
            return True
    return False


@dataclass(frozen=True)
class PointerDevice:
    """A mouse-class Raw Input device."""

    handle: int
    device_path: str
    friendly_name: str
    is_external: bool
    button_count: int | None = None

    @property
    def label(self) -> str:
        kind = "USB/external" if self.is_external else "Built-in"
        buttons = f", {self.button_count} buttons" if self.button_count else ""
        return f"{self.friendly_name} ({kind}{buttons})"


def _is_external_path(path: str) -> bool:
    upper = path.upper()
    if "ACPI" in upper or "ELAN" in upper or "SYN" in upper:
        return False
    if "VID_" in upper or "BLUETOOTH" in upper:
        return True
    return "USB" in upper


def _lookup_friendly_name(device_path: str) -> str | None:
    """Match a Raw Input device path to a SetupAPI friendly name."""
    device_info = win32.SP_DEVINFO_DATA()
    device_info.cbSize = ctypes.sizeof(win32.SP_DEVINFO_DATA)

    interface_data = win32.SP_DEVICE_INTERFACE_DATA()
    interface_data.cbSize = ctypes.sizeof(win32.SP_DEVICE_INTERFACE_DATA)

    dev_info_set = win32.SetupDiGetClassDevsW(
        ctypes.byref(win32.GUID_DEVINTERFACE_MOUSE),
        None,
        None,
        win32.DIGCF_PRESENT | win32.DIGCF_DEVICEINTERFACE,
    )
    if dev_info_set == wintypes.HANDLE(-1).value:
        return None

    try:
        index = 0
        while win32.SetupDiEnumDeviceInterfaces(
            dev_info_set, None, ctypes.byref(win32.GUID_DEVINTERFACE_MOUSE), index, ctypes.byref(interface_data)
        ):
            required = wintypes.DWORD(0)
            win32.SetupDiGetDeviceInterfaceDetailW(
                dev_info_set, ctypes.byref(interface_data), None, 0, ctypes.byref(required), None
            )
            if required.value == 0:
                index += 1
                continue

            detail = (ctypes.c_byte * required.value)()
            detail_struct = ctypes.cast(detail, ctypes.POINTER(win32.SP_DEVICE_INTERFACE_DETAIL_DATA_W)).contents
            detail_struct.cbSize = ctypes.sizeof(win32.SP_DEVICE_INTERFACE_DETAIL_DATA_W)

            if not win32.SetupDiGetDeviceInterfaceDetailW(
                dev_info_set,
                ctypes.byref(interface_data),
                detail,
                required,
                None,
                ctypes.byref(device_info),
            ):
                index += 1
                continue

            path_chars = ctypes.cast(
                ctypes.byref(detail_struct, ctypes.sizeof(win32.SP_DEVICE_INTERFACE_DETAIL_DATA_W)),
                ctypes.POINTER(wintypes.WCHAR),
            )
            interface_path = ctypes.wstring_at(path_chars)

            if interface_path.lower() != device_path.lower():
                index += 1
                continue

            prop_size = wintypes.DWORD(0)
            win32.SetupDiGetDeviceRegistryPropertyW(
                dev_info_set,
                ctypes.byref(device_info),
                win32.SPDRP_FRIENDLYNAME,
                None,
                None,
                0,
                ctypes.byref(prop_size),
            )
            if prop_size.value == 0:
                return None

            prop_buf = (wintypes.WCHAR * (prop_size.value // 2))()
            if win32.SetupDiGetDeviceRegistryPropertyW(
                dev_info_set,
                ctypes.byref(device_info),
                win32.SPDRP_FRIENDLYNAME,
                None,
                prop_buf,
                prop_size,
                None,
            ):
                return prop_buf.value
            return None
    finally:
        win32.SetupDiDestroyDeviceInfoList(dev_info_set)

    return None


def _fallback_name(device_path: str) -> str:
    upper = device_path.upper()
    if "VID_" in upper:
        start = upper.index("VID_")
        segment = upper[start : start + 17]
        return f"Mouse {segment.replace('_', ' ')}"
    if "ACPI" in upper:
        return "Built-in trackpad / touchpad"
    return device_path.split("#")[1] if "#" in device_path else device_path


def _get_mouse_button_count(handle: int) -> int | None:
    info = win32.RID_DEVICE_INFO()
    info.cbSize = ctypes.sizeof(win32.RID_DEVICE_INFO)
    size = wintypes.UINT(ctypes.sizeof(info))
    result = win32.GetRawInputDeviceInfoW(handle, win32.RIDI_DEVICEINFO, ctypes.byref(info), ctypes.byref(size))
    if result == wintypes.UINT(-1).value or info.dwType != win32.RIM_TYPEMOUSE:
        return None
    return info.mouse.dwNumberOfButtons


def enumerate_pointer_devices() -> list[PointerDevice]:
    """Return all mouse-class Raw Input devices, sorted external first."""
    count = wintypes.UINT(0)
    win32.GetRawInputDeviceList(None, ctypes.byref(count), ctypes.sizeof(win32.RAWINPUTDEVICELIST))
    if count.value == 0:
        return []

    devices = (win32.RAWINPUTDEVICELIST * count.value)()
    win32.GetRawInputDeviceList(
        devices, ctypes.byref(count), ctypes.sizeof(win32.RAWINPUTDEVICELIST)
    )

    results: list[PointerDevice] = []
    seen_paths: set[str] = set()

    for entry in devices:
        if entry.dwType != win32.RIM_TYPEMOUSE:
            continue
        path = get_device_name(entry.hDevice)
        if not path or path in seen_paths:
            continue
        seen_paths.add(path)

        friendly = _lookup_friendly_name(path) or _fallback_name(path)
        external = _is_external_path(path)
        buttons = _get_mouse_button_count(entry.hDevice)
        results.append(
            PointerDevice(
                handle=entry.hDevice,
                device_path=path,
                friendly_name=friendly,
                is_external=external,
                button_count=buttons,
            )
        )

    results.sort(key=lambda d: (not d.is_external, d.friendly_name.lower()))
    return results
