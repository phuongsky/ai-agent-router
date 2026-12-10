"""Shared filesystem helpers: crash-safe atomic writes and cross-process file locks."""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

try:  # POSIX
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]
    import msvcrt

LOCK_TIMEOUT_SECONDS = 30.0


def local_state_base() -> Path:
    """Return OS-appropriate per-user local data base directory."""
    if sys.platform == "win32":
        raw = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        raw = (
            os.environ.get("XDG_DATA_HOME")
            or os.environ.get("LOCALAPPDATA")
            or str(Path.home() / ".local" / "share")
        )
    return Path(raw).expanduser().resolve()


def app_home_default() -> Path:
    """Return AIRequirementRouter default state directory (respects ARR_HOME override)."""
    override = os.environ.get("ARR_HOME", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return local_state_base() / "AIRequirementRouter"


def atomic_write_text(path: Path, text: str, *, newline: str | None = "\n") -> None:
    """Write text via a uniquely named temp file in the same directory, then os.replace.

    Unique temp names keep concurrent writers from clobbering each other's temp file;
    fsync before replace avoids empty/partial files after a crash.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".arr-tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline=newline) as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


@contextlib.contextmanager
def file_lock(target: Path, timeout: float = LOCK_TIMEOUT_SECONDS) -> Iterator[None]:
    """Exclusive inter-process lock for `target` (uses a sibling `<name>.lock` file).

    Not re-entrant: do not nest locks on the same target in one process.
    """
    lock_path = target.with_name(target.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(lock_path, "a+b")  # noqa: SIM115 - closed in finally
    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                else:  # pragma: no cover - Windows
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out waiting for lock: {lock_path}") from None
                time.sleep(0.02)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            else:  # pragma: no cover - Windows
                handle.seek(0)
                with contextlib.suppress(OSError):
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        handle.close()
