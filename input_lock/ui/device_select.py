"""First-run USB mouse selection dialog."""

from __future__ import annotations

import customtkinter as ctk

from input_lock.devices.discovery import PointerDevice, enumerate_pointer_devices
from input_lock.settings import Settings, load_settings, save_settings


def show_device_select_dialog(
    *,
    title: str = "Select allowed mouse",
    prompt: str = "Choose the USB mouse that should keep working while keyboard and trackpad are locked:",
) -> PointerDevice | None:
    devices = enumerate_pointer_devices()
    if not devices:
        show_message("No pointer devices found.", "InputLock — device selection")
        return None

    selected: PointerDevice | None = None

    root = ctk.CTk()
    root.title(title)
    root.geometry("520x360")
    root.resizable(False, False)

    ctk.CTkLabel(root, text=prompt, wraplength=480, justify="left").pack(padx=16, pady=(16, 8), anchor="w")

    list_frame = ctk.CTkScrollableFrame(root, width=480, height=200)
    list_frame.pack(padx=16, pady=8, fill="both", expand=True)

    choice = ctk.StringVar(value=devices[0].device_path)

    for device in devices:
        ctk.CTkRadioButton(
            list_frame,
            text=device.label,
            variable=choice,
            value=device.device_path,
        ).pack(anchor="w", padx=8, pady=4)

    ctk.CTkLabel(
        list_frame,
        text="Device path (for troubleshooting):",
        text_color="gray",
    ).pack(anchor="w", padx=8, pady=(12, 0))

    path_label = ctk.CTkLabel(list_frame, text=devices[0].device_path, wraplength=440, justify="left", text_color="gray")
    path_label.pack(anchor="w", padx=8, pady=4)

    def _update_path(*_args: object) -> None:
        path = choice.get()
        path_label.configure(text=path)

    choice.trace_add("write", _update_path)

    button_row = ctk.CTkFrame(root, fg_color="transparent")
    button_row.pack(padx=16, pady=(8, 16), fill="x")

    def _cancel() -> None:
        root.destroy()

    def _confirm() -> None:
        nonlocal selected
        path = choice.get()
        for device in devices:
            if device.device_path == path:
                selected = device
                break
        root.destroy()

    ctk.CTkButton(button_row, text="Cancel", command=_cancel, width=100).pack(side="right", padx=(8, 0))
    ctk.CTkButton(button_row, text="Save", command=_confirm, width=100).pack(side="right")

    root.protocol("WM_DELETE_WINDOW", _cancel)
    root.mainloop()
    return selected


def ensure_allowed_mouse_selected(*, force: bool = False) -> Settings:
    """Load settings; prompt for mouse selection on first run or when forced."""
    settings = load_settings()
    if settings.has_allowed_mouse() and not force:
        return settings

    device = show_device_select_dialog()
    if device is None:
        return settings

    settings.allowed_mouse_device_path = device.device_path
    settings.allowed_mouse_friendly_name = device.friendly_name
    save_settings(settings)
    return settings


def show_message(message: str, title: str) -> None:
    root = ctk.CTk()
    root.withdraw()
    dialog = ctk.CTkToplevel(root)
    dialog.title(title)
    dialog.geometry("360x140")
    dialog.resizable(False, False)
    ctk.CTkLabel(dialog, text=message, wraplength=320).pack(padx=16, pady=16)
    ctk.CTkButton(dialog, text="OK", command=lambda: (dialog.destroy(), root.destroy())).pack(pady=(0, 16))
    dialog.grab_set()
    root.mainloop()
