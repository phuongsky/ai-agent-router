"""Migrate legacy ``.requirement-router/`` and Patch 6/7 layouts to Patch 8 ``.ctxscribe/``."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from ._fsutil import file_lock
from .registry import (
    CONFIG_FILE,
    CONFIG_NAME,
    LEGACY_CONFIG_NAME,
    MODULES_NAME,
    RouterError,
    _registry_path,
    ensure_gitignore_entry,
    load_registry,
    save_registry,
    write_json_atomic,
)


def _rewrite_module_files(modules: list[dict[str, Any]]) -> bool:
    changed = False
    old_prefix = f"{LEGACY_CONFIG_NAME}/"
    new_prefix = f"{CONFIG_NAME}/"
    for mod in modules:
        if isinstance(mod, dict) and isinstance(mod.get("file"), str):
            if mod["file"].startswith(old_prefix):
                mod["file"] = new_prefix + mod["file"][len(old_prefix):]
                changed = True
    return changed


def _merge_to_config_json(cfg_dir: Path) -> bool:
    """Merge ``modules.json`` + ``governance/governance.json`` into ``config.json``."""
    cfg_path = cfg_dir / CONFIG_FILE
    mod_path = cfg_dir / MODULES_NAME
    gov_meta_path = cfg_dir / "governance" / "governance.json"
    if cfg_path.is_file() and not mod_path.is_file() and not gov_meta_path.is_file():
        return False

    modules: list[dict[str, Any]] = []
    packs: list[dict[str, Any]] = []
    if cfg_path.is_file():
        try:
            existing = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            if isinstance(existing, dict):
                modules = list(existing.get("modules", []))
                packs = list((existing.get("governance") or {}).get("packs", []))
        except (OSError, json.JSONDecodeError):
            pass

    if mod_path.is_file():
        try:
            mdata = json.loads(mod_path.read_text(encoding="utf-8-sig"))
            if isinstance(mdata, dict) and isinstance(mdata.get("modules"), list):
                modules = mdata["modules"]
        except (OSError, json.JSONDecodeError):
            pass

    if gov_meta_path.is_file():
        try:
            gdata = json.loads(gov_meta_path.read_text(encoding="utf-8-sig"))
            if isinstance(gdata, dict) and isinstance(gdata.get("packs"), list):
                packs = gdata["packs"]
        except (OSError, json.JSONDecodeError):
            pass

    _rewrite_module_files(modules)
    write_json_atomic(cfg_path, {
        "schema_version": 2,
        "modules": modules,
        "governance": {"packs": packs},
    })
    if mod_path.is_file():
        mod_path.unlink()
    if gov_meta_path.is_file():
        gov_meta_path.unlink()
    return True


def _move_dir_contents(src: Path, dst: Path) -> bool:
    if not src.is_dir():
        return False
    dst.mkdir(parents=True, exist_ok=True)
    moved = False
    for item in list(src.iterdir()):
        target = dst / item.name
        if not target.exists():
            shutil.move(str(item), str(target))
            moved = True
    try:
        src.rmdir()
    except OSError:
        pass
    return moved


def _move_generated_files(cfg_dir: Path) -> bool:
    gen_dir = cfg_dir / "_generated"
    candidates = [
        cfg_dir / "requirements" / "_index.md",
        cfg_dir / "requirements" / "_routing-rules.md",
        cfg_dir / "export" / "requirements-bundle.md",
    ]
    moved = False
    for src in candidates:
        if src.is_file():
            gen_dir.mkdir(parents=True, exist_ok=True)
            dst = gen_dir / src.name
            if not dst.exists():
                shutil.move(str(src), str(dst))
                moved = True
            else:
                src.unlink()
    export_dir = cfg_dir / "export"
    if export_dir.is_dir():
        try:
            export_dir.rmdir()
        except OSError:
            pass
    return moved


def _update_registry_entry(root: Path) -> bool:
    reg_path = _registry_path()
    if not reg_path.exists():
        return False
    resolved_root = root.resolve()
    changed = False
    with file_lock(reg_path):
        reg = load_registry()
        for proj in reg.get("projects", []):
            try:
                p_root = Path(proj["root"]).expanduser().resolve()
            except Exception:
                continue
            if p_root == resolved_root:
                target_mf = f"{CONFIG_NAME}/{CONFIG_FILE}"
                if proj.get("modules_file") != target_mf:
                    proj["modules_file"] = target_mf
                    changed = True
        if changed:
            save_registry(reg)
    return changed


def migrate_project(
    root: Path,
    *,
    project_id: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Migrate ``.requirement-router/`` and Patch 6/7 layouts to Patch 8 ``.ctxscribe/``."""
    resolved_root = root.expanduser().resolve()
    old_dir = resolved_root / LEGACY_CONFIG_NAME
    new_dir = resolved_root / CONFIG_NAME

    if old_dir.exists() and new_dir.exists():
        raise RouterError(
            f"Both {LEGACY_CONFIG_NAME}/ and {CONFIG_NAME}/ exist in {resolved_root}; "
            "resolve manually before migrating."
        )
    if not old_dir.exists() and not new_dir.exists():
        raise RouterError(f"No {LEGACY_CONFIG_NAME}/ or {CONFIG_NAME}/ directory found in {resolved_root}")

    needs_dir_rename = old_dir.exists()
    active_dir = old_dir if needs_dir_rename else new_dir
    needs_config_merge = (
        (active_dir / MODULES_NAME).is_file()
        or (active_dir / "governance" / "governance.json").is_file()
    )
    needs_analysis_move = (active_dir / "governance" / ".doc" / "modules").is_dir()
    needs_generated_move = any(
        p.is_file()
        for p in (
            active_dir / "requirements" / "_index.md",
            active_dir / "requirements" / "_routing-rules.md",
            active_dir / "export" / "requirements-bundle.md",
        )
    )

    if not (needs_dir_rename or needs_config_merge or needs_analysis_move or needs_generated_move):
        return {
            "status": "already_migrated",
            "dry_run": dry_run,
            "project_id": project_id,
            "root": str(resolved_root),
            "config_dir": CONFIG_NAME,
        }

    if dry_run:
        return {
            "status": "dry_run",
            "dry_run": True,
            "project_id": project_id,
            "root": str(resolved_root),
            "from": LEGACY_CONFIG_NAME if needs_dir_rename else CONFIG_NAME,
            "to": CONFIG_NAME,
            "will_rename_dir": needs_dir_rename,
            "will_merge_config_json": needs_config_merge,
            "will_move_analysis": needs_analysis_move,
            "will_move_generated": needs_generated_move,
        }

    if needs_dir_rename:
        old_dir.rename(new_dir)

    updated_config = _merge_to_config_json(new_dir)
    moved_analysis = _move_dir_contents(new_dir / "governance" / ".doc" / "modules", new_dir / "analysis")
    moved_generated = _move_generated_files(new_dir)
    updated_registry = _update_registry_entry(resolved_root)
    ensure_gitignore_entry(resolved_root)

    return {
        "status": "migrated",
        "dry_run": False,
        "project_id": project_id,
        "root": str(resolved_root),
        "from": LEGACY_CONFIG_NAME if needs_dir_rename else CONFIG_NAME,
        "to": CONFIG_NAME,
        "updated_config_json": updated_config,
        "moved_analysis": moved_analysis,
        "moved_generated": moved_generated,
        "updated_registry": updated_registry,
    }
