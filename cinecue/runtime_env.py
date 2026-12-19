from __future__ import annotations

import os
import sys
from typing import Any


def has_gui_display() -> bool:
    """True when headed Chromium can open a window on this machine."""
    if sys.platform in ("win32", "darwin"):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def resolve_bms_headless(config: dict[str, Any] | None = None) -> bool:
    """
    Whether BookMyShow fetches should use headless Chromium.

    Headed mode requires a GUI (Windows/macOS or Linux with DISPLAY).
    Override with env BMS_HEADLESS=1|0.
    """
    env = os.environ.get("BMS_HEADLESS", "").strip().lower()
    if env in ("1", "true", "yes"):
        return True
    if env in ("0", "false", "no"):
        return False

    if not has_gui_display():
        return True

    if config is not None and "headless" in config:
        return bool(config["headless"])
    return False


def bms_runtime_hint() -> str | None:
    if has_gui_display():
        return None
    return (
        "This server has no display (Docker/Linux). BookMyShow needs a headed browser on "
        "your PC: run `cinecue dev` on Windows and open http://localhost:5173 — "
        "do not use the Docker backend for scraping."
    )
