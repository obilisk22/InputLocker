"""Phase 1 CLI — validate keyboard/mouse hooks and USB mouse passthrough."""

from __future__ import annotations

import argparse
import sys
import time

from input_lock.app import InputLockService
from input_lock.devices.discovery import enumerate_pointer_devices
from input_lock.settings import load_settings, save_settings
from input_lock.ui.device_select import ensure_allowed_mouse_selected


def _list_devices() -> int:
    devices = enumerate_pointer_devices()
    if not devices:
        print("No pointer devices found.")
        return 1

    print(f"Found {len(devices)} pointer device(s):\n")
    for index, device in enumerate(devices, start=1):
        kind = "external" if device.is_external else "built-in"
        print(f"{index}. {device.friendly_name} [{kind}]")
        if device.button_count:
            print(f"   Buttons: {device.button_count}")
        print(f"   Path: {device.device_path}\n")
    return 0


def _run_lock_test(duration: int, force_select: bool) -> int:
    settings = ensure_allowed_mouse_selected(force=force_select)
    if not settings.has_allowed_mouse():
        print("No mouse selected. Exiting.")
        return 1

    print(f"Allowed mouse: {settings.allowed_mouse_friendly_name}")
    print(f"Device path:   {settings.allowed_mouse_device_path}")
    print()
    print(f"Locking keyboard, trackpad, and non-allowed mice for {duration} seconds...")
    print("Test: type on keyboard (blocked), move trackpad (blocked), use USB mouse (should work).")
    print("Emergency unlock: Ctrl+Alt+Del -> Task Manager -> end this process.\n")

    service = InputLockService(settings)
    try:
        service.lock()
        time.sleep(duration)
    finally:
        service.shutdown()
        print("Unlocked. All inputs should work normally.")

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="InputLock hook prototype")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("list-devices", help="Enumerate pointer devices")

    lock_parser = sub.add_parser("lock-test", help="Lock inputs for a timed test")
    lock_parser.add_argument("--seconds", type=int, default=30, help="Lock duration (default: 30)")
    lock_parser.add_argument("--select-mouse", action="store_true", help="Force mouse selection dialog")

    select_parser = sub.add_parser("select-mouse", help="Open mouse selection dialog")
    select_parser.add_argument("--force", action="store_true", help="Re-select even if already configured")

    args = parser.parse_args(argv)

    if args.command == "list-devices":
        return _list_devices()
    if args.command == "lock-test":
        return _run_lock_test(args.seconds, args.select_mouse)
    if args.command == "select-mouse":
        settings = ensure_allowed_mouse_selected(force=args.force)
        if settings.has_allowed_mouse():
            print(f"Saved: {settings.allowed_mouse_friendly_name}")
            print(settings.allowed_mouse_device_path)
            return 0
        print("Selection cancelled.")
        return 1

    settings = load_settings()
    if settings.has_allowed_mouse():
        print(f"Configured mouse: {settings.allowed_mouse_friendly_name}")
        print("Run: python -m scripts.hook_prototype list-devices")
        print("Run: python -m scripts.hook_prototype lock-test")
    else:
        print("No mouse configured yet.")
        print("Run: python -m scripts.hook_prototype select-mouse")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
