"""Compatibility __main__ shim for ``python -m requirement_router``."""

from __future__ import annotations

from ctxscribe.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
