"""Compatibility shim for the renamed ``ctxscribe`` package (retained for 2 minor versions)."""

from __future__ import annotations

import importlib
import sys

_SUBMODULES = (
    "_fsutil",
    "_paths",
    "agent_adapters",
    "analysis",
    "brg",
    "brg_templates",
    "context_sync",
    "core",
    "governance",
    "governance.engine",
    "migrate",
    "registry",
    "requirements",
    "scan",
    "secret_filter",
    "server",
    "token_optimizer",
    "upgrade",
)

for _name in _SUBMODULES:
    try:
        _mod = importlib.import_module(f"ctxscribe.{_name}")
        sys.modules[f"{__name__}.{_name}"] = _mod
        if "." not in _name:
            globals()[_name] = _mod
    except ModuleNotFoundError:
        pass
