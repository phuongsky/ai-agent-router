"""One-time move from the pre-2.3 ``.requirement-router/`` directory to ``.ctxscribe/``."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Any

from . import analysis, context_sync, requirements
from ._fsutil import atomic_write_text, file_lock
from .governance import engine as gov_engine
from .layout import dot_static_layout, ensure_readme, static_layout_pending
from .registry import (
    ANALYSIS_DIR,
    CONFIG_NAME,
    LEGACY_ANALYSIS_REL,
    LEGACY_CONFIG_NAME,
    MODULES_NAME,
    RouterError,
    auto_register_project,
    find_project_by_path,
    get_modules,
    migration_needed,
)

_CONTEXT_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")
_OLD_ANALYSIS = f"{CONFIG_NAME}/{LEGACY_ANALYSIS_REL}"


def _rekey_locks(new_dir: Path, dry_run: bool) -> int:
    """Rewrite ``.arr-lock.json`` keys; file hashes stay valid because contents are unchanged."""
    count = 0
    for lock_path in sorted(new_dir.rglob(gov_engine.LOCK_NAME)):
        try:
            data = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        prefix = LEGACY_CONFIG_NAME + "/"
        rekeyed = {
            (CONFIG_NAME + "/" + k[len(prefix):] if k.startswith(prefix) else k): v
            for k, v in data.items()
        }
        if rekeyed != data:
            count += 1
            if not dry_run:
                atomic_write_text(lock_path, json.dumps(rekeyed, indent=2, sort_keys=True))
    return count


def _rewrite_json_paths(path: Path, dry_run: bool) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    new_text = text.replace(LEGACY_CONFIG_NAME, CONFIG_NAME)
    if new_text == text:
        return False
    if not dry_run:
        atomic_write_text(path, new_text)
    return True


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _rewrite_tree_text(root: Path, new_dir: Path) -> int:
    """Replace the old directory name in remaining text files (links, indexes, user notes).

    Runs after the pack sync, so most pristine generated files were already regenerated from the
    new templates; this touches what is left (BRG documents, indexes, seed files, edited files).
    A file that was still pristine (hash equals its lock entry) stays pristine: its lock entry is
    updated, so it is not reported as user-modified afterwards.
    """
    locks: dict[Path, dict[str, str]] = {}
    for lock_path in new_dir.rglob(gov_engine.LOCK_NAME):
        try:
            loaded = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(loaded, dict):
            locks[lock_path] = {str(k): str(v) for k, v in loaded.items()}
    dirty: set[Path] = set()
    count = 0
    for path in sorted(new_dir.rglob("*")):
        if (
            not path.is_file()
            or path.name == gov_engine.LOCK_NAME
            or path.suffix not in {".md", ".json", ".yaml", ".yml", ".txt"}
        ):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if LEGACY_CONFIG_NAME not in text and _OLD_ANALYSIS not in text:
            continue
        updated = text.replace(LEGACY_CONFIG_NAME, CONFIG_NAME).replace(
            _OLD_ANALYSIS, f"{CONFIG_NAME}/{ANALYSIS_DIR}",
        )
        atomic_write_text(path, updated)
        count += 1
        key = path.relative_to(root).as_posix()
        for lock_path, entries in locks.items():
            if entries.get(key) == _sha(text):
                entries[key] = _sha(updated)
                dirty.add(lock_path)
    for lock_path in dirty:
        atomic_write_text(lock_path, json.dumps(locks[lock_path], indent=2, sort_keys=True))
    return count


def _rewrite_gitignore(root: Path, dry_run: bool) -> bool:
    path = root / ".gitignore"
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    new_text = text.replace(LEGACY_CONFIG_NAME, CONFIG_NAME)
    if new_text == text:
        return False
    if not dry_run:
        atomic_write_text(path, new_text)
    return True


def _move_analysis(base: Path, dry_run: bool) -> dict[str, Any]:
    """Move ``governance/.doc/modules`` to ``analysis`` and drop the redundant domain table."""
    out: dict[str, Any] = {}
    src, dest = base / LEGACY_ANALYSIS_REL, base / ANALYSIS_DIR
    if src.is_dir() and not dest.exists():
        out["analysis_moved"] = f"{LEGACY_ANALYSIS_REL} -> {ANALYSIS_DIR}"
        if not dry_run:
            os.replace(src, dest)
            doc_dir = src.parent  # governance/.doc
            leftovers = [p for p in doc_dir.rglob("*") if p.is_file()]
            if doc_dir.name == ".doc" and all(p.name == "README.md" for p in leftovers):
                shutil.rmtree(doc_dir, ignore_errors=True)  # README-only stub from old versions
    modules_md = base / "governance" / ".investigation" / "domains" / "_modules.md"
    if modules_md.is_file():
        out["removed_duplicate_module_table"] = True
        if not dry_run:
            modules_md.unlink()
            lock_path = modules_md.parent.parent / gov_engine.LOCK_NAME
            if lock_path.is_file():
                try:
                    lock = json.loads(lock_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    lock = None
                if isinstance(lock, dict):
                    kept = {k: v for k, v in lock.items() if not str(k).endswith("/domains/_modules.md")}
                    if kept != lock:
                        atomic_write_text(lock_path, json.dumps(kept, indent=2, sort_keys=True))
    return out


def run_migrate(root: Path, *, dry_run: bool = False) -> dict[str, Any]:
    """Bring a project to the current layout and refresh everything that embeds old paths.

    Two independent, idempotent steps: ``.requirement-router/`` -> ``.ctxscribe/`` (2.3) and
    ``governance/.doc/modules`` -> ``analysis`` (2.3). User-edited files are never overwritten.
    """
    root = Path(os.path.abspath(root.expanduser()))
    old, new = root / LEGACY_CONFIG_NAME, root / CONFIG_NAME
    if old.is_dir() and new.exists():
        raise RouterError(
            f"Both {LEGACY_CONFIG_NAME}/ and {CONFIG_NAME}/ exist in {root}. "
            "Merge or remove one of them by hand, then re-run `ctxscribe migrate`."
        )
    if not migration_needed(root) and not static_layout_pending(new):
        readme_created = new.is_dir() and not dry_run and ensure_readme(new)
        return {
            "status": "already_migrated" if new.is_dir() else "nothing_to_migrate",
            "root": str(root),
            "dry_run": dry_run,
            **({"readme_created": True} if readme_created else {}),
        }
    rename_dir = old.is_dir()

    result: dict[str, Any] = {
        "status": "dry_run" if dry_run else "migrated",
        "root": str(root),
        "dry_run": dry_run,
    }
    if rename_dir:
        result["renamed"] = f"{LEGACY_CONFIG_NAME}/ -> {CONFIG_NAME}/"
    if dry_run:
        base = old if rename_dir else new
        if rename_dir:
            result["lock_files_rekeyed"] = _count_lock_changes(old)
            result["gitignore_updated"] = _rewrite_gitignore(root, True)
        result.update(_move_analysis(base, True))
        dotted = dot_static_layout(base, dry_run=True)
        if dotted["moved"] or dotted["conflicts"]:
            result["dotted_layout"] = dotted
        return result

    if rename_dir:
        with file_lock(root / ".ctxscribe-migrate"):
            os.replace(old, new)
        result["lock_files_rekeyed"] = _rekey_locks(new, False)
        result["modules_json_updated"] = _rewrite_json_paths(new / MODULES_NAME, False)
        _rewrite_json_paths(new / "new_modules.json", False)
        result["gitignore_updated"] = _rewrite_gitignore(root, False)
        lock_file = root / ".ctxscribe-migrate.lock"
        if lock_file.exists():
            lock_file.unlink(missing_ok=True)
    result.update(_move_analysis(new, False))
    dotted = dot_static_layout(new)
    if dotted["moved"] or dotted["conflicts"]:
        result["dotted_layout"] = dotted
    if ensure_readme(new):
        result["readme_created"] = True

    project = find_project_by_path(root)
    if project is None:
        # Every other command resolves projects through the registry, so register it now
        # (no re-scan: modules.json already exists) and refresh the generated files below.
        reg = auto_register_project(root, auto_scan=False)
        project = find_project_by_path(root)
        result["registered_as"] = reg["project_id"]
    if project is not None:
        pid = project["id"]
        modules = get_modules(project)
        if (new / "governance" / "governance.json").is_file():
            gov = gov_engine.sync_packs(root, pid, modules)
            result["governance_synced"] = gov.get("synced_packs", [])
        requirements.ensure_requirements_meta_files(pid, create_if_missing=True)
        if (new / ANALYSIS_DIR).is_dir():
            analysis.rebuild_index(pid)
        targets = [
            name for name in _CONTEXT_FILES if context_sync.find_context_files(root, name)
        ]
        if targets:
            context_sync.sync_context(pid, targets=targets)
            result["context_synced"] = targets
    result["text_files_rewritten"] = _rewrite_tree_text(root, new)
    return result


def _count_lock_changes(directory: Path) -> int:
    count = 0
    prefix = LEGACY_CONFIG_NAME + "/"
    for lock_path in directory.rglob(gov_engine.LOCK_NAME):
        try:
            data = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and any(str(k).startswith(prefix) for k in data):
            count += 1
    return count
