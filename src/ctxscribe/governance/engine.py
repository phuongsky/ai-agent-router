"""Governance pack engine: render, track, sync, and validate governance packs."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .._fsutil import atomic_write_text, file_lock
from ..core import GovernancePackNotFound, UnsafePath, safe_path
from ..registry import (
    CONFIG_FILE,
    active_modules,
    project_config_name,
    uses_unified_config,
)

PACKS_DIR = Path(__file__).parent / "packs"
GOV_REL = ".ctxscribe/governance"
LOCK_NAME = ".arr-lock.json"
GOV_META_NAME = "governance.json"
TOKEN = re.compile(r"\{\{(\w+)\}\}")
PACK_ID_RE = re.compile(r"[a-z_][a-z0-9_-]{1,31}")
MODULE_ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
MAX_LINES = 300
AGENTS_MAX_LINES = 60
GOV_BLOCK_BEGIN = "<!-- arr-gov:begin packs -->"
GOV_BLOCK_END = "<!-- arr-gov:end -->"


@dataclass(frozen=True)
class Planned:
    """A single planned file output produced by a governance pack."""

    dest: str  # Relative POSIX path from project root
    content: str
    kind: str  # "seed" (user-owned after creation) or "managed" (machine-regenerated)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _render(text: str, ctx: dict[str, str]) -> str:
    return TOKEN.sub(lambda m: ctx.get(m.group(1), m.group(0)), text)


def _atomic_write(path: Path, text: str) -> None:
    atomic_write_text(path, text.rstrip() + "\n")


def _gov_rel(root: Path | None = None) -> str:
    if root is None:
        return GOV_REL
    return f"{project_config_name(root)}/governance"


def _pack_base_rel(pack_dir: str, root: Path | None = None) -> str:
    gov = _gov_rel(root)
    clean = pack_dir.strip("/")
    if not clean or clean == ".":
        return gov
    return f"{gov}/{clean}"


def _validate_module_id(module_id: str) -> str:
    if (
        not module_id
        or ".." in module_id
        or "/" in module_id
        or "\\" in module_id
        or not MODULE_ID_RE.fullmatch(module_id)
    ):
        raise UnsafePath(f"Unsafe module ID for governance pack domain: {module_id!r}")
    return module_id


def load_pack(pack_id: str) -> dict[str, Any]:
    """Load pack.json for a registered governance pack."""
    if not PACK_ID_RE.fullmatch(pack_id):
        raise GovernancePackNotFound(f"Unknown governance pack: {pack_id}")
    path = PACKS_DIR / pack_id / "pack.json"
    if not path.is_file():
        raise GovernancePackNotFound(f"Unknown governance pack: {pack_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def list_available_packs() -> list[dict[str, Any]]:
    """Return metadata for all built-in governance packs."""
    packs: list[dict[str, Any]] = []
    if not PACKS_DIR.is_dir():
        return packs
    for entry in sorted(PACKS_DIR.iterdir(), key=lambda p: p.name):
        meta_path = entry / "pack.json"
        if entry.is_dir() and meta_path.is_file():
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            packs.append(data)
    return packs


def load_governance_meta(root: Path) -> dict[str, Any]:
    """Read governance metadata from ``config.json`` (or legacy ``governance/governance.json``)."""
    cfg_name = project_config_name(root)
    if uses_unified_config(root):
        cfg_path = safe_path(root, f"{cfg_name}/{CONFIG_FILE}")
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            gov = cfg.get("governance") if isinstance(cfg, dict) else None
            if isinstance(gov, dict):
                return {"schema_version": 1, "packs": gov.get("packs", []), "modules": []}
        except (OSError, json.JSONDecodeError):
            pass
    meta_path = safe_path(root, f"{_gov_rel(root)}/{GOV_META_NAME}")
    if not meta_path.is_file():
        return {"schema_version": 1, "packs": [], "modules": []}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"schema_version": 1, "packs": [], "modules": []}


def parse_frontmatter(text: str) -> dict[str, Any]:
    """Parse safe YAML-subset frontmatter: scalars, inline lists [a, b], folded '>' values."""
    normalized = text.replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n", normalized, re.DOTALL)
    if not m:
        return {}
    data: dict[str, Any] = {}
    key = ""
    for line in m.group(1).splitlines():
        if line[:1] in (" ", "\t") and key:
            prev = str(data.get(key, ""))
            data[key] = f"{prev} {line.strip()}".strip()
            continue
        k, sep, v = line.partition(":")
        if not sep:
            continue
        key, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            data[key] = [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
        elif v in (">", ">-", "|"):
            data[key] = ""
        else:
            data[key] = v.strip("\"'")
    return data


def plan_pack(
    pack_id: str,
    project_id: str,
    modules: list[dict[str, Any]],
    root: Path | None = None,
) -> list[Planned]:
    """Build deterministic list of planned files for a governance pack and project modules."""
    pack = load_pack(pack_id)
    tpl_root = PACKS_DIR / pack_id / "templates"
    managed = set(pack.get("managed", []))
    base = _pack_base_rel(str(pack.get("dir", pack_id)), root)

    module_ids = [_validate_module_id(str(m.get("id", ""))) for m in modules]
    primary_module_id = "general" if "general" in module_ids else (module_ids[0] if module_ids else "general")

    base_ctx = {
        "project_id": project_id,
        "pack_id": str(pack["id"]),
        "pack_version": str(pack["version"]),
        "primary_module_id": primary_module_id,
    }

    plan: list[Planned] = []
    for src in sorted(p for p in tpl_root.rglob("*") if p.is_file()):
        rel = src.relative_to(tpl_root).as_posix()
        text = src.read_text(encoding="utf-8")
        kind = "managed" if rel in managed else "seed"
        if "__module__" in rel:
            for m in modules:
                mid = _validate_module_id(str(m["id"]))
                ctx = {
                    **base_ctx,
                    "module_id": mid,
                    "module_name": str(m.get("name", mid)),
                    "module_aliases": ", ".join(str(a) for a in m.get("aliases", [])),
                }
                rendered_rel = rel.replace("__module__", mid)
                plan.append(Planned(f"{base}/{rendered_rel}", _render(text, ctx), kind))
        else:
            plan.append(Planned(f"{base}/{rel}", _render(text, base_ctx), kind))

    if (tpl_root / "domains").is_dir():
        rows = "\n".join(
            f"| `{m['id']}` | {m.get('name', m['id'])} | "
            f"[domains/{m['id']}/]({m['id']}/context.md) |"
            for m in modules
        )
        modules_md = (
            "# Domains (auto-generated from modules.json — do not edit manually)\n\n"
            "| Module | Name | Profile |\n"
            "|---|---|---|\n"
            f"{rows}"
        )
        plan.append(Planned(f"{base}/domains/_modules.md", modules_md, "managed"))

    return plan


def _apply_plan_unlocked(
    root: Path,
    pack_dir: str,
    plan: list[Planned],
    *,
    dry_run: bool = False,
    overwrite_modified: bool = False,
) -> dict[str, list[str]]:
    """Apply planned files atomically using SHA-256 lockfile to preserve user modifications."""
    base = _pack_base_rel(pack_dir, root)
    lock_path = safe_path(root, f"{base}/{LOCK_NAME}")
    lock: dict[str, str] = {}
    if lock_path.is_file():
        try:
            loaded = json.loads(lock_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                lock = {str(k): str(v) for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            lock = {}

    res: dict[str, list[str]] = {
        "created": [],
        "updated": [],
        "unchanged": [],
        "skipped_modified": [],
    }
    for item in plan:
        target = safe_path(root, item.dest)
        normalized_content = item.content.rstrip() + "\n"
        new_hash = _sha(normalized_content)
        if not target.exists():
            action = "created"
        else:
            cur = _sha(target.read_text(encoding="utf-8"))
            if cur == new_hash:
                action = "unchanged"
            elif item.kind == "managed" or lock.get(item.dest) == cur or overwrite_modified:
                action = "updated"
            else:
                action = "skipped_modified"

        res[action].append(item.dest)
        if action in ("created", "updated") and not dry_run:
            _atomic_write(target, item.content)
            lock[item.dest] = new_hash
        elif action == "unchanged":
            lock.setdefault(item.dest, new_hash)

    if not dry_run:
        _atomic_write(lock_path, json.dumps(lock, indent=2, sort_keys=True))
    return res


def apply_plan(
    root: Path,
    pack_dir: str,
    plan: list[Planned],
    *,
    dry_run: bool = False,
    overwrite_modified: bool = False,
) -> dict[str, list[str]]:
    """Apply planned files atomically using SHA-256 lockfile (serialized across processes)."""
    if dry_run:
        return _apply_plan_unlocked(root, pack_dir, plan, dry_run=True,
                                    overwrite_modified=overwrite_modified)
    lock_path = safe_path(root, f"{_pack_base_rel(pack_dir, root)}/{LOCK_NAME}")
    with file_lock(lock_path):
        return _apply_plan_unlocked(root, pack_dir, plan, dry_run=False,
                                    overwrite_modified=overwrite_modified)


def build_manifest(pack_root: Path, pack: dict[str, Any]) -> dict[str, Any]:
    """Generate manifest.json dynamically from on-disk frontmatter and directory tree."""
    workflows: dict[str, Any] = {}
    wf_dir = pack_root / "workflows"
    if wf_dir.is_dir():
        for f in sorted(wf_dir.glob("*.md")):
            if f.name.startswith("_"):
                continue
            fm = parse_frontmatter(f.read_text(encoding="utf-8"))
            workflows[f.stem] = {
                "path": f"workflows/{f.name}",
                "description": fm.get("description", ""),
                "triggers": fm.get("triggers", []),
                "inputs": fm.get("inputs", []),
                "domains": fm.get("domains", []),
                "capabilities": fm.get("capabilities", []),
                "output": fm.get("output", ""),
            }

    caps: dict[str, Any] = {}
    cap_root = pack_root / "capabilities"
    if cap_root.is_dir():
        for d in sorted(cap_root.iterdir()):
            method = d / "method.md"
            if d.is_dir() and method.is_file():
                fm = parse_frontmatter(method.read_text(encoding="utf-8"))
                phase = str(fm.get("phase", "0"))
                caps[d.name] = {
                    "path": f"capabilities/{d.name}/method.md",
                    "phase": int(phase) if phase.isdigit() else 0,
                    "use_when": fm.get("use_when", ""),
                    "not_when": fm.get("not_when", ""),
                }

    dom_root = pack_root / "domains"
    domains = (
        sorted(d.name for d in dom_root.iterdir() if d.is_dir())
        if dom_root.is_dir()
        else []
    )
    return {
        "schema_version": 1,
        "pack": pack["id"],
        "version": pack["version"],
        "mode": pack.get("mode", "read-only"),
        "writable": pack.get("writable", []),
        "workflows": workflows,
        "capabilities": caps,
        "domains": domains,
    }


def _pack_markdown_files(pack_id: str, pack_root: Path) -> list[Path]:
    """Return Markdown files belonging exclusively to this pack."""
    if pack_id == "_base":
        files: list[Path] = []
        agents = pack_root / "AGENTS.md"
        if agents.is_file():
            files.append(agents)
        common_dir = pack_root / ".ai" / "common"
        if common_dir.is_dir():
            files.extend(sorted(common_dir.rglob("*.md")))
        return files
    return sorted(pack_root.rglob("*.md"))


def validate_pack(
    root: Path,
    pack_id: str,
    modules: list[dict[str, Any]],
    *,
    all_modules: bool = False,
) -> list[dict[str, str]]:
    """Validate an installed governance pack without platform-specific scripts."""
    modules = active_modules(root, modules, include_all=all_modules)
    pack = load_pack(pack_id)
    pack_dir = str(pack.get("dir", pack_id))
    base_rel = _pack_base_rel(pack_dir, root)
    pack_root = safe_path(root, base_rel)
    resolved_root = root.resolve()

    if pack_id == "_base":
        ready = (pack_root / "AGENTS.md").is_file() and (pack_root / ".ai" / "common").is_dir()
    else:
        ready = pack_root.is_dir()

    if not ready:
        hint = "arr governance init" if pack_id == "_base" else f"arr governance pack add {pack_id}"
        return [{
            "level": "error",
            "path": pack_dir,
            "message": f"Pack '{pack_id}' is not installed. Run: {hint}",
        }]

    issues: list[dict[str, str]] = []
    tpl_root = PACKS_DIR / pack_id / "templates"
    man = build_manifest(pack_root, pack)

    for _name, wf in man["workflows"].items():
        for dom in wf.get("domains", []):
            if dom not in man["domains"]:
                issues.append({
                    "level": "error",
                    "path": wf["path"],
                    "message": f"Domain does not exist: {dom}",
                })
        for cap in wf.get("capabilities", []):
            if cap not in man["capabilities"]:
                issues.append({
                    "level": "error",
                    "path": wf["path"],
                    "message": f"Capability does not exist: {cap}",
                })
        out_tpl = wf.get("output", "")
        if out_tpl and not (pack_root / out_tpl).is_file():
            issues.append({
                "level": "error",
                "path": wf["path"],
                "message": f"Output template does not exist: {out_tpl}",
            })

    if (tpl_root / "domains" / "__module__").is_dir():
        for m in modules:
            mid = str(m["id"])
            if mid not in man["domains"]:
                issues.append({
                    "level": "warning",
                    "path": "domains/",
                    "message": (
                        f"Module '{mid}' is missing a domain directory. "
                        "Run: arr governance sync"
                    ),
                })

    link_re = re.compile(r"\]\((?!https?:|mailto:|#)([^)\s]+)\)")
    for md in _pack_markdown_files(pack_id, pack_root):
        rel = md.relative_to(pack_root).as_posix()
        text = md.read_text(encoding="utf-8")
        line_count = len(text.splitlines())
        if md.name == "AGENTS.md" and line_count > AGENTS_MAX_LINES:
            issues.append({
                "level": "warning",
                "path": rel,
                "message": f"AGENTS.md exceeds {AGENTS_MAX_LINES} lines ({line_count}). Keep concise.",
            })
        elif line_count > MAX_LINES:
            issues.append({
                "level": "warning",
                "path": rel,
                "message": f"File exceeds {MAX_LINES} lines ({line_count}); consider splitting.",
            })

        for link in link_re.findall(text):
            target_part = link.split("#")[0].split("?")[0]
            if not target_part:
                continue
            target_resolved = (md.parent / target_part).resolve()
            try:
                target_resolved.relative_to(resolved_root)
            except ValueError:
                issues.append({
                    "level": "error",
                    "path": rel,
                    "message": f"Link escapes project root: {link}",
                })
                continue
            if not target_resolved.exists():
                issues.append({
                    "level": "error",
                    "path": rel,
                    "message": f"Broken relative link: {link}",
                })

    return issues


def _record_installed_pack(root: Path, pack: dict[str, Any]) -> dict[str, Any]:
    meta = load_governance_meta(root)
    existing = [p for p in meta.get("packs", []) if p.get("id") != pack["id"]]
    existing.append({
        "id": pack["id"],
        "version": pack["version"],
        "dir": pack.get("dir", pack["id"]),
        "description": pack.get("description", ""),
    })
    existing.sort(key=lambda p: (0 if p["id"] == "_base" else 1, p["id"]))
    new_meta = {
        "schema_version": 1,
        "packs": existing,
    }
    if uses_unified_config(root):
        cfg_name = project_config_name(root)
        cfg_path = safe_path(root, f"{cfg_name}/{CONFIG_FILE}")
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            cfg = {}
        if not isinstance(cfg, dict):
            cfg = {}
        cfg["governance"] = {"packs": existing}
        _atomic_write(cfg_path, json.dumps(cfg, indent=2, ensure_ascii=False))
        return new_meta
    meta_path = safe_path(root, f"{_gov_rel(root)}/{GOV_META_NAME}")
    _atomic_write(meta_path, json.dumps(new_meta, indent=2, ensure_ascii=False))
    return new_meta
    return new_meta


def update_governance_readme_packs_block(root: Path, meta: dict[str, Any]) -> None:
    """Update managed pack index inside governance/README.md using arr-gov markers."""
    readme_path = safe_path(root, f"{_gov_rel(root)}/README.md")
    if not readme_path.is_file():
        return

    packs = meta.get("packs", [])
    rows = []
    for p in packs:
        pid = p.get("id", "")
        pdir = p.get("dir", pid)
        pver = p.get("version", "")
        pdesc = p.get("description", "")
        loc = f"[`{pdir}/`]({pdir}/)" if pdir != "." else "`.` (root)"
        rows.append(f"| `{pid}` | `{pver}` | {loc} | {pdesc} |")

    table = "\n".join(rows) if rows else "| — | — | — | *No packs registered yet* |"
    block = "\n".join([
        GOV_BLOCK_BEGIN,
        "## 📦 Installed Governance Packs",
        "",
        "> Auto-generated section — do not edit manually.",
        "",
        "| Pack | Version | Directory | Purpose |",
        "|---|---|---|---|",
        table,
        GOV_BLOCK_END,
    ])

    content = readme_path.read_text(encoding="utf-8")
    marker_re = re.compile(
        re.escape(GOV_BLOCK_BEGIN) + r".*?" + re.escape(GOV_BLOCK_END),
        re.DOTALL,
    )
    if GOV_BLOCK_BEGIN in content and GOV_BLOCK_END in content:
        new_content = marker_re.sub(block, content)
    else:
        new_content = content.rstrip() + "\n\n" + block + "\n"

    if new_content != content:
        _atomic_write(readme_path, new_content)


def pack_add(
    root: Path,
    project_id: str,
    modules: list[dict[str, Any]],
    pack_id: str,
    *,
    dry_run: bool = False,
    overwrite_modified: bool = False,
    all_modules: bool = False,
) -> dict[str, Any]:
    """Install or update a governance pack and build its disk-driven manifest.json.

    Per-module scaffolding is created only for active modules (see ``active_modules``) unless
    ``all_modules`` is set.
    """
    pack = load_pack(pack_id)
    pack_dir = str(pack.get("dir", pack_id))
    modules = active_modules(root, modules, include_all=all_modules)
    result = apply_plan(
        root,
        pack_dir,
        plan_pack(pack_id, project_id, modules, root=root),
        dry_run=dry_run,
        overwrite_modified=overwrite_modified,
    )
    if not dry_run:
        pack_root = safe_path(root, _pack_base_rel(pack_dir, root))
        if pack_id != "_base" or (pack_root / "workflows").is_dir():
            manifest_rel = f"{_pack_base_rel(pack_dir, root)}/manifest.json"
            manifest = Planned(
                manifest_rel,
                json.dumps(build_manifest(pack_root, pack), indent=2, ensure_ascii=False),
                "managed",
            )
            for k, v in apply_plan(root, pack_dir, [manifest]).items():
                result[k].extend(v)
        meta = _record_installed_pack(root, pack)
        update_governance_readme_packs_block(root, meta)

    return {
        "pack": pack_id,
        "version": pack["version"],
        "dir": pack_dir,
        "dry_run": dry_run,
        **result,
    }


def list_packs_for_project(root: Path) -> dict[str, Any]:
    """Return available built-in packs with their installation status for a project."""
    meta = load_governance_meta(root)
    installed_map = {p.get("id"): p for p in meta.get("packs", []) if p.get("id")}
    items: list[dict[str, Any]] = []
    for pack in list_available_packs():
        pid = pack["id"]
        inst = installed_map.get(pid)
        items.append({
            "id": pid,
            "version": pack["version"],
            "dir": pack["dir"],
            "description": pack.get("description", ""),
            "mode": pack.get("mode", "read-only"),
            "installed": inst is not None,
            "installed_version": inst.get("version") if inst else None,
        })
    return {
        "available_packs": items,
        "installed_packs": meta.get("packs", []),
    }


def sync_packs(
    root: Path,
    project_id: str,
    modules: list[dict[str, Any]],
    pack_id: str | None = None,
    *,
    dry_run: bool = False,
    all_modules: bool = False,
) -> dict[str, Any]:
    """Sync installed governance packs when modules.json or templates change."""
    if pack_id:
        load_pack(pack_id)
        targets = [pack_id]
    else:
        meta = load_governance_meta(root)
        targets = [str(p["id"]) for p in meta.get("packs", []) if p.get("id")]
        if not targets:
            gov_root = safe_path(root, _gov_rel(root))
            if gov_root.is_dir():
                targets = ["_base"]
                for pack in list_available_packs():
                    pid = pack["id"]
                    if pid != "_base" and (gov_root / pack["dir"]).is_dir():
                        targets.append(pid)

    results = [
        pack_add(root, project_id, modules, pid, dry_run=dry_run, overwrite_modified=False,
                 all_modules=all_modules)
        for pid in targets
    ]
    return {
        "project_id": project_id,
        "dry_run": dry_run,
        "synced_packs": results,
    }


def validate_all(
    root: Path,
    modules: list[dict[str, Any]],
    pack_id: str | None = None,
    *,
    all_modules: bool = False,
) -> dict[str, Any]:
    """Validate a specific pack or all installed packs in the project."""
    if pack_id:
        pack_ids = [pack_id]
    else:
        meta = load_governance_meta(root)
        pack_ids = [str(p["id"]) for p in meta.get("packs", []) if p.get("id")]
        if not pack_ids:
            pack_ids = ["investigation"]

    all_issues: list[dict[str, str]] = []
    for pid in pack_ids:
        for issue in validate_pack(root, pid, modules, all_modules=all_modules):
            tagged = {"pack": pid, **issue}
            all_issues.append(tagged)

    return {
        "ok": not any(i["level"] == "error" for i in all_issues),
        "packs": pack_ids,
        "error_count": sum(1 for i in all_issues if i["level"] == "error"),
        "warning_count": sum(1 for i in all_issues if i["level"] == "warning"),
        "issues": all_issues,
    }


def get_packs_status(root: Path) -> dict[str, Any]:
    """Inspect installed packs and count user-modified seed files vs .arr-lock.json."""
    meta = load_governance_meta(root)
    installed = list(meta.get("packs", []))
    modified_files: list[str] = []

    for p in installed:
        pack_dir = str(p.get("dir", p.get("id", "")))
        base = _pack_base_rel(pack_dir, root)
        lock_path = safe_path(root, f"{base}/{LOCK_NAME}")
        if not lock_path.is_file():
            continue
        try:
            lock = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(lock, dict):
            continue
        for rel_dest, recorded_hash in lock.items():
            if rel_dest.endswith("manifest.json") or rel_dest.endswith("_modules.md"):
                continue
            target = safe_path(root, str(rel_dest))
            if target.is_file():
                cur = _sha(target.read_text(encoding="utf-8"))
                if cur != recorded_hash:
                    modified_files.append(str(rel_dest))

    return {
        "packs": installed,
        "modified_files": sorted(set(modified_files)),
        "skipped_modified_count": len(set(modified_files)),
    }
