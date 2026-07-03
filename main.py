"""InputLock entry point."""

from __future__ import annotations

import sys


def _check_dependencies() -> None:
    """Fail fast with a clear message if Pillow's binary extension is broken."""
    try:
        from PIL import Image  # noqa: F401
    except ImportError as exc:
        if getattr(sys, "frozen", False):
            print("InputLock failed to start: image library is missing from the build.", file=sys.stderr)
        else:
            print(
                "Pillow is not installed correctly (missing native _imaging module).\n"
                "From the project folder with the venv activated, run:\n"
                "  python -m pip uninstall -y pillow\n"
                "  python -m pip install --only-binary=:all: \"Pillow>=10.0\"\n",
                file=sys.stderr,
            )
        raise SystemExit(1) from exc


def main() -> int:
    _check_dependencies()

    from input_lock.single_instance import SingleInstanceGuard
    from input_lock.ui.tray import TrayApp

    guard = SingleInstanceGuard()
    if not guard.acquire():
        print("InputLock is already running.", file=sys.stderr)
        return 1

    TrayApp().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
