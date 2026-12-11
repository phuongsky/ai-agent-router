"""Compatibility CLI shim for ``python -m requirement_router.cli``."""

from __future__ import annotations

from ctxscribe.cli import *  # noqa: F403
from ctxscribe.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
