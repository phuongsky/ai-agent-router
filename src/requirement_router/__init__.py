"""Deprecated import name. The package is now ``ctxscribe``.

``import requirement_router`` and ``import requirement_router.core`` keep working: every
``requirement_router.<x>`` resolves to the same module object as ``ctxscribe.<x>``.
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys
import warnings

_OLD = "requirement_router"
_NEW = "ctxscribe"


class _AliasLoader(importlib.abc.Loader):
    def __init__(self, target: str) -> None:
        self._target = target

    def create_module(self, spec):  # type: ignore[no-untyped-def]
        return importlib.import_module(self._target)

    def exec_module(self, module) -> None:  # type: ignore[no-untyped-def]
        return None


class _AliasFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):  # type: ignore[no-untyped-def]
        if fullname.startswith(_OLD + "."):
            real = _NEW + fullname[len(_OLD):]
            try:
                real_spec = importlib.util.find_spec(real)
            except (ImportError, ValueError):
                return None
            if real_spec is None:
                return None
            return importlib.util.spec_from_loader(
                fullname, _AliasLoader(real), is_package=real_spec.submodule_search_locations is not None,
            )
        return None


if not any(isinstance(f, _AliasFinder) for f in sys.meta_path):
    sys.meta_path.insert(0, _AliasFinder())

warnings.warn(
    "The 'requirement_router' import name is deprecated; import 'ctxscribe' instead.",
    DeprecationWarning,
    stacklevel=2,
)
_real = importlib.import_module(_NEW)
__version__ = _real.__version__
__path__ = list(_real.__path__)  # lets `from requirement_router import core` find submodules
