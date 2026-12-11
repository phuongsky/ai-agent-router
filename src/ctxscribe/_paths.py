"""Per-user data locations shared by the registry, UTO storage, and the agent adapters.

Windows:      %LOCALAPPDATA%\\<name>
macOS/Linux:  $XDG_DATA_HOME/<name>, default ~/.local/share/<name>

Earlier versions used ``~/AppData/Local`` on macOS/Linux for the registry and the adapter
files. Data already stored there keeps being used (nothing is moved or deleted) until the new
location exists.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def data_root() -> Path:
    """Base directory for per-user application data on this platform."""
    local = os.environ.get("LOCALAPPDATA", "").strip()
    if local:
        return Path(local).expanduser()
    if sys.platform == "win32":
        return Path.home() / "AppData" / "Local"
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    if xdg and Path(xdg).expanduser().is_absolute():
        return Path(xdg).expanduser()
    return Path.home() / ".local" / "share"


def legacy_root() -> Path | None:
    """Old POSIX default (``~/AppData/Local``); None when it is the real data root."""
    legacy = Path.home() / "AppData" / "Local"
    return None if legacy == data_root() else legacy


def resolve_data_path(*parts: str) -> Path:
    """Return ``data_root()/parts``, falling back to legacy location if only that one exists."""
    current = data_root().joinpath(*parts)
    if current.exists():
        return current
    legacy = legacy_root()
    if legacy is not None:
        old = legacy.joinpath(*parts)
        if old.exists():
            return old
    return current
