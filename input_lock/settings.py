"""Load and save InputLock settings."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Settings:
    allowed_mouse_device_path: str | None = None
    allowed_mouse_friendly_name: str | None = None

    def has_allowed_mouse(self) -> bool:
        return bool(self.allowed_mouse_device_path)


def settings_dir() -> Path:
    base = os.environ.get("APPDATA")
    if not base:
        raise OSError("APPDATA environment variable is not set")
    return Path(base) / "InputLock"


def settings_path() -> Path:
    return settings_dir() / "settings.json"


def load_settings() -> Settings:
    path = settings_path()
    if not path.is_file():
        return Settings()
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    return Settings(
        allowed_mouse_device_path=data.get("allowed_mouse_device_path"),
        allowed_mouse_friendly_name=data.get("allowed_mouse_friendly_name"),
    )


def save_settings(settings: Settings) -> None:
    directory = settings_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = settings_path()
    payload = asdict(settings)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
