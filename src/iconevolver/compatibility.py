"""Explicit compatibility with existing IconPress profiles and environment settings."""

import os
from pathlib import Path


def profile_root():
    """Keep one existing library authoritative until an explicit offline migration.

    Do not copy a live database or create a second, diverging library on startup.
    New installations use IconEvolver. Existing installations retain their original
    directory until migrated while both versions are closed.
    """
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    current, legacy = base / "IconEvolver", base / "IconPress"
    if current.exists() and legacy.exists():
        raise OSError("Both IconEvolver and IconPress profiles exist. Resolve the profile migration before continuing.")
    return legacy if legacy.exists() else current


def environment(name, default=None):
    """Explicit new settings win, including empty/disabled values; no silent enable."""
    if not name.startswith("ICONEVOLVER_"):
        raise ValueError("Expected an IconEvolver configuration name.")
    if name in os.environ:
        return os.environ[name]
    return os.environ.get(name.replace("ICONEVOLVER_", "ICONPRESS_", 1), default)
