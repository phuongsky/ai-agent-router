"""Project registry, module registry, normalization, and path-safety helpers."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ._fsutil import atomic_write_text, file_lock
from ._paths import resolve_app_data_dir

APP_HOME = (
    Path(os.environ.get("CTXSCRIBE_HOME") or os.environ["ARR_HOME"])
    if (os.environ.get("CTXSCRIBE_HOME") or os.environ.get("ARR_HOME"))
    else resolve_app_data_dir("ctxscribe", "AIRequirementRouter")
).expanduser().resolve()
REGISTRY_PATH = APP_HOME / "projects.json"
CONFIG_NAME = ".ctxscribe"
LEGACY_CONFIG_NAME = ".requirement-router"
CONFIG_FILE = "config.json"
MODULES_NAME = "modules.json"
MIN_RULE_CONFIDENCE = 0.45

_DEFAULT_APP_HOME = APP_HOME
_DEFAULT_REGISTRY_PATH = REGISTRY_PATH


class RouterError(Exception):
    """Base error for user-actionable router errors."""


class ProjectNotFound(RouterError):
    pass


class InvalidConfiguration(RouterError):
    pass


class UnsafePath(RouterError):
    pass


class GovernancePackNotFound(RouterError):
    pass


def _app_home() -> Path:
    core_mod = sys.modules.get("ctxscribe.core") or sys.modules.get("requirement_router.core")
    if core_mod is not None:
        return Path(core_mod.APP_HOME)
    return APP_HOME


def _registry_path() -> Path:
    core_mod = sys.modules.get("ctxscribe.core") or sys.modules.get("requirement_router.core")
    if core_mod is not None:
        reg = Path(core_mod.REGISTRY_PATH)
        home = Path(core_mod.APP_HOME)
        if reg == _DEFAULT_REGISTRY_PATH and home != _DEFAULT_APP_HOME:
            return home / "projects.json"
        return reg
    return REGISTRY_PATH


def resolve_project_config_dir(root: Path) -> tuple[Path, bool]:
    """Return ``(config_dir, is_legacy)`` for ``root``.

    Prefers ``.ctxscribe/``, falls back to ``.requirement-router/`` (read-write) if present,
    and defaults to ``.ctxscribe/`` for new projects.
    """
    primary = root / CONFIG_NAME
    if primary.exists():
        return primary, False
    legacy = root / LEGACY_CONFIG_NAME
    if legacy.exists():
        return legacy, True
    return primary, False


def project_config_name(root: Path) -> str:
    """Return the active config directory name (``.ctxscribe`` or ``.requirement-router``)."""
    return resolve_project_config_dir(root)[0].name


def resolve_config_file(root: Path) -> Path:
    """Return ``<cfg>/config.json`` if present, else ``<cfg>/modules.json`` if present, else ``<cfg>/config.json``."""
    cfg_dir, _ = resolve_project_config_dir(root)
    unified = cfg_dir / CONFIG_FILE
    if unified.is_file():
        return unified
    legacy = cfg_dir / MODULES_NAME
    if legacy.is_file():
        return legacy
    return unified


def uses_unified_config(root: Path) -> bool:
    """Return True when the project uses ``config.json`` (Patch 8 unified layout)."""
    cfg_dir, _ = resolve_project_config_dir(root)
    return (cfg_dir / CONFIG_FILE).is_file()


def now_local() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def normalize(text: str) -> str:
    value = unicodedata.normalize("NFD", text.casefold())
    value = "".join(c for c in value if unicodedata.category(c) != "Mn")
    value = value.replace("đ", "d")
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def slugify(text: str) -> str:
    """Return a URL-safe, lowercase hyphenated slug for text."""
    cleaned = normalize(text)
    slug = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return slug or "project"


def fingerprint(text: str) -> str:
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()[:20]


def ensure_home() -> None:
    app_home = _app_home()
    reg_path = _registry_path()
    app_home.mkdir(parents=True, exist_ok=True)
    reg_path.parent.mkdir(parents=True, exist_ok=True)
    if not reg_path.exists():
        write_json_atomic(reg_path, {"schema_version": 1, "projects": []})


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InvalidConfiguration(f"Cannot read JSON file {path}: {exc}") from exc


def write_json_atomic(path: Path, data: Any) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n", newline=None)


def load_registry() -> dict[str, Any]:
    ensure_home()
    reg_path = _registry_path()
    data = read_json(reg_path, {"schema_version": 1, "projects": []})
    if not isinstance(data, dict) or not isinstance(data.get("projects"), list):
        raise InvalidConfiguration(f"Invalid registry schema: {reg_path}")
    return data


def save_registry(data: dict[str, Any]) -> None:
    write_json_atomic(_registry_path(), data)


def register_project(project_id: str, name: str, path: str) -> dict[str, Any]:
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise RouterError(f"Project directory does not exist: {root}")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{1,63}", project_id):
        raise RouterError(
            "project_id must be 2-64 chars: letters, numbers, dot, underscore, hyphen."
        )
    config_dir, _is_legacy = resolve_project_config_dir(root)
    cfg_name = config_dir.name
    config_dir.mkdir(parents=True, exist_ok=True)
    ensure_gitignore_entry(root)
    unified_path = config_dir / CONFIG_FILE
    legacy_mod_path = config_dir / MODULES_NAME
    if unified_path.exists():
        cfg_file_rel = f"{cfg_name}/{CONFIG_FILE}"
        active_cfg_path = unified_path
    elif legacy_mod_path.exists():
        cfg_file_rel = f"{cfg_name}/{MODULES_NAME}"
        active_cfg_path = legacy_mod_path
    else:
        cfg_file_rel = f"{cfg_name}/{CONFIG_FILE}"
        active_cfg_path = unified_path
        write_json_atomic(active_cfg_path, {
            "schema_version": 2,
            "modules": default_modules(cfg_name)["modules"],
            "governance": {"packs": []},
        })

    ensure_home()
    with file_lock(_registry_path()):  # read-modify-write must not interleave across processes
        data = load_registry()
        projects = [
            p for p in data["projects"] if p.get("id", "").casefold() != project_id.casefold()
        ]
        projects.append({
            "id": project_id,
            "name": name.strip() or project_id,
            "root": str(root),
            "enabled": True,
            "modules_file": cfg_file_rel,
        })
        data["projects"] = sorted(projects, key=lambda p: p["id"].casefold())
        save_registry(data)

    return {
        "project_id": project_id,
        "name": name or project_id,
        "root": str(root),
        "modules_file": str(active_cfg_path),
    }


_GITIGNORE_HEADER = (
    "# AI Requirement Router (local-only artifacts; requirements and governance stay shareable)"
)
_GITIGNORE_ENTRIES = (
    f"{CONFIG_NAME}/**/*.arr-tmp",
    f"{CONFIG_NAME}/**/*.lock",
    f"{CONFIG_NAME}/*.lock",
    f"{CONFIG_NAME}/new_modules.json",
)


def ensure_gitignore_entry(root: Path) -> bool:
    """Ignore only local/transient artifacts so modules/requirements/governance stay shareable.

    A pre-existing whole-directory entry (`.requirement-router/`) is respected as the
    user's explicit choice (private mode) and left unchanged.
    """
    cfg_name = project_config_name(root)
    gitignore_entries = (
        f"{cfg_name}/**/*.arr-tmp",
        f"{cfg_name}/**/*.lock",
        f"{cfg_name}/*.lock",
        f"{cfg_name}/new_modules.json",
    )
    gitignore_path = root / ".gitignore"
    content = ""
    if gitignore_path.exists():
        try:
            content = gitignore_path.read_text(encoding="utf-8")
        except OSError:
            return False
    lines = {line.strip() for line in content.splitlines()}
    if f"{cfg_name}/" in lines or cfg_name in lines:
        return False
    missing = [e for e in gitignore_entries if e not in lines]
    if not missing:
        return False
    delimiter = "" if not content else ("\n" if content.endswith("\n") else "\n\n")
    block = "\n".join([_GITIGNORE_HEADER, *missing]) + "\n"
    try:
        gitignore_path.write_text(content + delimiter + block, encoding="utf-8")
    except OSError:
        return False
    return True


def auto_register_project(
    path: str | Path = ".",
    project_id: str = "",
    name: str = "",
    auto_scan: bool = True,
) -> dict[str, Any]:
    """Register project, auto-scan codebase, and append discovered modules in one step."""
    from .scan import scan_project

    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise RouterError(f"Project directory does not exist: {root}")
    derived_id = slugify(root.name)[:64].strip("-")
    if len(derived_id) < 2:
        derived_id = f"{derived_id or 'app'}-project"
    clean_id = project_id.strip() or derived_id
    clean_name = name.strip() or root.name

    config_dir, _ = resolve_project_config_dir(root)
    cfg_path = resolve_config_file(root)
    created_config = not cfg_path.exists()
    reg = register_project(clean_id, clean_name, str(root))
    reg["created_config"] = created_config

    if auto_scan:
        try:
            scan_res = scan_project(clean_id)
            gen_modules = scan_res.get("generated_modules", [])
            added_res = None
            if gen_modules:
                added_res = add_modules(clean_id, gen_modules)
            reg["scan"] = {
                "scanned": True,
                "generated_modules_count": len(gen_modules),
                "added_modules": added_res.get("added", []) if added_res else [],
            }
        except Exception:
            reg["scan"] = {"scanned": False, "generated_modules_count": 0, "added_modules": []}

    cfg_name = project_config_name(root)
    reg["governance_hint"] = (
        f"To scaffold Business Rule Governance (BRG) in {cfg_name}/governance, "
        "run: ctxscribe governance init"
    )
    return reg


def default_modules(config_name: str = CONFIG_NAME) -> dict[str, Any]:
    """Seed only the catch-all module; real modules come from `ctxscribe scan` or `add-modules`."""
    return {
        "schema_version": 1,
        "modules": [
            {
                "id": "general",
                "name": "General",
                "file": f"{config_name}/requirements/general/general-requirement.md",
                "aliases": [
                    "general", "system", "global", "settings", "configuration",
                    "cấu hình chung", "he thong", "hệ thống",
                ],
            },
        ],
    }


def active_modules(
    root: Path,
    modules: list[dict[str, Any]],
    *,
    include_all: bool = False,
) -> list[dict[str, Any]]:
    """Modules that deserve governance scaffolding (domain profiles, rule folders).

    A module is active when it is ``general``, is flagged ``"scaffold": true`` in modules.json,
    already has a recorded requirement (``## REQ-`` heading), or has a saved analysis.
    ``include_all=True`` restores the old behaviour of scaffolding every registered module.
    """
    if include_all:
        return list(modules)
    config_dir, _ = resolve_project_config_dir(root)
    active: list[dict[str, Any]] = []
    for mod in modules:
        mid = str(mod.get("id", ""))
        if not mid:
            continue
        if mid == "general" or mod.get("scaffold") is True:
            active.append(mod)
            continue
        req_dir = config_dir / "requirements" / mid
        has_req = False
        if req_dir.is_dir():
            for f in req_dir.glob("*-requirement.md"):
                try:
                    if "\n## REQ-" in "\n" + f.read_text(encoding="utf-8"):
                        has_req = True
                        break
                except OSError:
                    continue
        analysis_dir = config_dir / "analysis" / mid
        legacy_analysis_dir = config_dir / "governance" / ".doc" / "modules" / mid
        has_analysis = (
            (analysis_dir.is_dir() and any(analysis_dir.glob("*.md")))
            or (legacy_analysis_dir.is_dir() and any(legacy_analysis_dir.glob("*.md")))
        )
        if has_req or has_analysis:
            active.append(mod)
    return active


def get_projects() -> list[dict[str, Any]]:
    return load_registry()["projects"]


def find_project_by_path(path: str | Path | None = None) -> dict[str, Any] | None:
    """Return the registered enabled project whose root contains path (defaults to CWD)."""
    target = Path(path if path is not None else Path.cwd()).expanduser().resolve()
    matches: list[tuple[int, dict[str, Any]]] = []
    for item in get_projects():
        if not item.get("enabled", True):
            continue
        root = Path(item["root"]).expanduser().resolve()
        try:
            target.relative_to(root)
        except ValueError:
            continue
        resolved_item = dict(item)
        resolved_item["root"] = str(root)
        matches.append((len(root.parts), resolved_item))
    if not matches:
        return None
    matches.sort(key=lambda pair: pair[0], reverse=True)
    return matches[0][1]


def get_project(project_id: str) -> dict[str, Any]:
    for item in get_projects():
        if item.get("id", "").casefold() == project_id.casefold() and item.get("enabled", True):
            root = Path(item["root"]).expanduser().resolve()
            if not root.is_dir():
                raise ProjectNotFound(f"Registered project folder is missing: {root}")
            item = dict(item)
            item["root"] = str(root)
            return item
    raise ProjectNotFound(f"Project '{project_id}' is not registered or is disabled.")


def safe_path(root: Path, relative_path: str) -> Path:
    if not relative_path or Path(relative_path).is_absolute():
        raise UnsafePath("Only non-empty relative paths are allowed.")
    resolved_root = root.resolve()
    target = (resolved_root / relative_path).resolve()
    try:
        target.relative_to(resolved_root)
    except ValueError as exc:
        raise UnsafePath("Target path escapes the registered project root.") from exc
    return target


def get_modules(project: dict[str, Any]) -> list[dict[str, Any]]:
    root = Path(project["root"])
    cfg_name = project_config_name(root)
    rel = project.get("modules_file", "")
    path = safe_path(root, rel) if rel else resolve_config_file(root)
    if not path.exists():
        path = resolve_config_file(root)
    data = read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("modules"), list):
        raise InvalidConfiguration(f"Invalid modules registry: {path}")
    modules = data["modules"]
    ids = [m.get("id", "").casefold() for m in modules]
    if len(ids) != len(set(ids)):
        raise InvalidConfiguration(f"Duplicate module IDs in {path}")
    for module in modules:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{1,63}", module.get("id", "")):
            raise InvalidConfiguration(f"Invalid module id in {path}: {module.get('id')}")
        safe_path(root, module.get("file", ""))
    return modules


def add_modules(
    project_id: str,
    new_modules: list[dict[str, Any]],
    dry_run: bool = False,
) -> dict[str, Any]:
    """Append new modules to .requirement-router/modules.json safely."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()

    if not isinstance(new_modules, list):
        raise RouterError("Input must be a list of module definitions.")

    allowed_keys = {"id", "name", "file", "aliases"}
    clean_input: list[dict[str, Any]] = []
    for idx, mod in enumerate(new_modules):
        if not isinstance(mod, dict):
            raise RouterError(f"Module #{idx} must be a JSON object.")
        unknown = set(mod.keys()) - allowed_keys
        if unknown:
            raise RouterError(f"Module #{idx} contains unknown keys: {', '.join(sorted(unknown))}")

        mod_id = str(mod.get("id", "")).strip()
        if not re.fullmatch(r"^[a-z0-9]+(-[a-z0-9]+)*$", mod_id) or len(mod_id) > 40:
            raise RouterError(
                f"Invalid module id '{mod_id}': "
                "must match '^[a-z0-9]+(-[a-z0-9]+)*$' and length <= 40."
            )

        name = str(mod.get("name", "")).strip()
        if not name:
            raise RouterError(f"Module '{mod_id}' name must be a non-empty string.")

        file_path = str(mod.get("file", "")).strip()
        if (
            not file_path.endswith(".md")
            or ".." in file_path
            or file_path.startswith("/")
            or "\\" in file_path
        ):
            raise RouterError(
                f"Module '{mod_id}' file must be a relative POSIX path ending in .md: {file_path}"
            )
        safe_path(root, file_path)

        raw_aliases = mod.get("aliases", [])
        if not isinstance(raw_aliases, list):
            raise RouterError(f"Module '{mod_id}' aliases must be a list of strings.")

        aliases: list[str] = []
        for alias in raw_aliases:
            ca = str(alias).strip().lower()
            if ca and ca not in aliases:
                aliases.append(ca)

        clean_input.append({
            "id": mod_id,
            "name": name,
            "file": file_path,
            "aliases": aliases,
        })

    config_dir, _ = resolve_project_config_dir(root)
    config_dir.mkdir(parents=True, exist_ok=True)
    modules_path = resolve_config_file(root)
    existing_data = read_json(modules_path, default={"schema_version": 2, "modules": []})
    existing_modules = existing_data.get("modules", [])

    existing_ids = {m["id"].casefold(): m["id"] for m in existing_modules}
    existing_alias_map: dict[str, str] = {}
    for m in existing_modules:
        m_id = m["id"]
        existing_alias_map[m_id.casefold()] = m_id
        for a in m.get("aliases", []):
            existing_alias_map[a.casefold()] = m_id

    added_modules: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    rejected: list[dict[str, str]] = []

    for mod in clean_input:
        mid = mod["id"]
        mid_cf = mid.casefold()

        if mid_cf in existing_ids:
            skipped.append({"id": mid, "reason": "skipped_existing"})
            continue

        conflict_alias: str | None = None
        conflicting_mod: str | None = None
        for a in mod["aliases"]:
            a_cf = a.casefold()
            if a_cf in existing_alias_map:
                conflict_alias = a
                conflicting_mod = existing_alias_map[a_cf]
                break

        if conflict_alias is not None:
            rejected.append({
                "id": mid,
                "code": "ALIAS_CONFLICT",
                "message": f"alias '{conflict_alias}' already used by module '{conflicting_mod}'",
            })
            continue

        added_modules.append(mod)
        existing_alias_map[mid_cf] = mid
        for a in mod["aliases"]:
            existing_alias_map[a.casefold()] = mid

    total_modules = len(existing_modules) + len(added_modules)

    if not dry_run and added_modules:
        updated_modules = existing_modules + added_modules
        write_json_atomic(modules_path, {"schema_version": 1, "modules": updated_modules})

    return {
        "project_id": project_id,
        "dry_run": dry_run,
        "added": [m["id"] for m in added_modules],
        "skipped": skipped,
        "rejected": rejected,
        "total_modules": total_modules,
    }
