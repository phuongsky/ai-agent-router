"""Git sharing inspection and multi-IDE agent context file synchronization."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from ._fsutil import atomic_write_text
from .registry import (
    CONFIG_NAME,
    LEGACY_CONFIG_NAME,
    MODULES_NAME,
    RouterError,
    UnsafePath,
    get_modules,
    get_project,
    project_config_name,
    resolve_config_file,
    safe_path,
)

_CONTEXT_SKIP_DIRS = frozenset({
    CONFIG_NAME, LEGACY_CONFIG_NAME, ".git", "node_modules", ".venv", "venv", "__pycache__",
    "dist", "build", ".pytest_cache", ".ruff_cache", ".mypy_cache",
    ".tox", ".eggs", "coverage", ".next", ".nuxt", "target", "bin", "obj",
    ".vs", ".idea",
})


def _default_context_folder(filename: str) -> str:
    """Return the hidden directory used when creating a missing context file."""
    stem = re.sub(r"[^a-z0-9_-]", "", Path(filename).stem.lower())
    if stem in ("agent", "agents"):
        return ".agent"
    return f".{stem}" if stem else ".agent"


def _is_primary_agents_name(filename: str) -> bool:
    return Path(filename).name.upper() in ("AGENTS.MD", "AGENT.MD")


def find_context_files(root: Path, target_spec: str) -> list[Path]:
    """Find existing context files in `root` matching `target_spec` (respecting skip dirs)."""
    clean = target_spec.strip()
    if not clean:
        return []
    if "/" in clean or "\\" in clean:
        candidate = safe_path(root, clean)
        return [candidate] if candidate.is_file() else []

    target_lower = clean.lower()
    matches: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in _CONTEXT_SKIP_DIRS and not (Path(dirpath) / d).is_symlink()
        )
        for fname in filenames:
            if fname.lower() != target_lower:
                continue
            cand = Path(dirpath) / fname
            if cand.is_symlink():
                continue
            try:
                rel = cand.relative_to(root).as_posix()
                safe_path(root, rel)
            except (UnsafePath, ValueError):
                continue
            matches.append(cand)
    matches.sort(key=lambda p: (len(p.relative_to(root).parts), p.relative_to(root).as_posix()))
    return matches


def _resolve_context_target_paths(root: Path, target_spec: str) -> list[Path]:
    """Resolve existing paths in codebase or map bare filenames to default hidden folders."""
    clean = target_spec.strip()
    if not clean:
        return []
    if "/" in clean or "\\" in clean:
        return [safe_path(root, clean)]
    found = find_context_files(root, clean)
    if found:
        return found
    default_rel = f"{_default_context_folder(clean)}/{clean}"
    return [safe_path(root, default_rel)]


def resolve_primary_agents_path(
    root: Path,
    candidates: list[Path] | None = None,
) -> Path:
    """Return the single canonical AGENTS.md inside ``<config_dir>/AGENTS.md``."""
    cfg_name = project_config_name(root)
    return safe_path(root, f"{cfg_name}/AGENTS.md")


def render_pointer_block(config_dir_name: str = CONFIG_NAME) -> str:
    """Return the compact pointer block pointing to ``<cfg>/AGENTS.md``."""
    target = f"{config_dir_name}/AGENTS.md"
    return (
        "<!-- arr:begin v1 -->\n"
        f"@{target}\n"
        f"If your client does not auto-expand `@` file imports, read `{target}` before making changes.\n"
        "<!-- arr:end -->"
    )


def _render_context_block(modules: list[dict[str, Any]], root: Path | None = None) -> str:
    lines = [
        "<!-- arr:begin v1 -->",
        "### Requirements Index",
        'Run `arr search --query "<keyword>"` before adding new requirements.',
        (
            "**Analysis cache:** before analyzing how existing code/screens/modules work, run "
            '`arr analysis find --query "<keywords>"`; on a `fresh` hit answer from its TL;DR. '
            "Never write report.md/analysis.md in the working directory; persist with "
            "`arr analysis save` (one file per subject)."
        ),
    ]
    for m in sorted(modules, key=lambda x: x["id"]):
        mid = m["id"]
        mfile = m.get("file", "")
        aliases = m.get("aliases", [])
        alias_str = f" ({', '.join(aliases[:3])})" if aliases else ""
        lines.append(f"- **{mid}**: `{mfile}`{alias_str}")

    if root is not None:
        from .governance.engine import load_governance_meta

        cfg_name = project_config_name(root)
        gov_root = root / cfg_name / "governance"
        gov_agents = gov_root / "AGENTS.md"
        gdata = load_governance_meta(root)
        has_packs = bool(gdata.get("packs"))
        if gov_agents.is_file() or has_packs:
            lines.append("")
            lines.append("### Governance")
            if gov_agents.is_file():
                lines.append(f"- **Entrypoint**: `{cfg_name}/governance/AGENTS.md`")
            pack_list = [
                f"`{p['id']}` ({p.get('dir', p['id'])})"
                for p in gdata.get("packs", [])
                if p.get("id") and p.get("id") != "_base"
            ]
            if pack_list:
                lines.append(f"- **Installed Packs**: {', '.join(pack_list)}")
            if (gov_root / ".investigation").is_dir():
                lines.append(
                    f"- **Investigation Shorthand (`arr-investigation/`)**: "
                    f"Load `{cfg_name}/governance/.investigation/AGENTS.md` "
                    f"(read-only) and save reports to `{cfg_name}/governance/"
                    f".investigation/cases/<YYYY-MM-DD>-<slug>/report.md`."
                )

    lines.append("<!-- arr:end -->")
    return "\n".join(lines)


def get_sync_status(project_id: str) -> dict[str, Any]:
    """Inspect Git tracking status, duplicate IDs, and context block freshness."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()

    modules_data = get_modules(project)
    cfg_rel = resolve_config_file(root).relative_to(root).as_posix()
    file_paths: list[str] = [cfg_rel]
    for mod in modules_data:
        mod_file = mod.get("file")
        if mod_file and mod_file not in file_paths:
            file_paths.append(mod_file)

    git_available = False
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        git_available = proc.returncode == 0
    except OSError:
        git_available = False

    git_statuses: dict[str, str] = {}
    ignored_paths: set[str] = set()

    if git_available:
        try:
            status_proc = subprocess.run(
                ["git", "status", "--porcelain", "--"] + file_paths,
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            for line in status_proc.stdout.splitlines():
                if len(line) >= 4:
                    code = line[:2].strip()
                    path_str = line[3:].strip().strip('"').replace("\\", "/")
                    git_statuses[path_str] = "untracked" if code == "??" else "modified"

            check_proc = subprocess.run(
                ["git", "check-ignore", "--"] + file_paths,
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            for line in check_proc.stdout.splitlines():
                stripped = line.strip().strip('"').replace("\\", "/")
                if stripped:
                    ignored_paths.add(stripped)
        except OSError:
            pass

    files_report: list[dict[str, Any]] = []
    for fp in file_paths:
        full_path = safe_path(root, fp)
        exists = full_path.is_file()
        if not exists:
            state = "missing"
        elif not git_available:
            state = "untracked"
        elif fp in ignored_paths:
            state = "ignored"
        elif fp in git_statuses:
            state = git_statuses[fp]
        else:
            state = "committed"
        files_report.append({"path": fp, "exists": exists, "git_state": state})

    req_pattern = re.compile(r"^##\s+(REQ-[A-Za-z0-9]+-\d+)", re.MULTILINE)
    id_locations: dict[str, list[dict[str, Any]]] = {}
    for mod in modules_data:
        mod_file = mod.get("file")
        if not mod_file:
            continue
        try:
            full_path = safe_path(root, mod_file)
            if full_path.is_file():
                lines = full_path.read_text(encoding="utf-8").splitlines()
                for line_idx, line in enumerate(lines, 1):
                    match = req_pattern.match(line)
                    if match:
                        rid = match.group(1)
                        id_locations.setdefault(rid, []).append({"file": mod_file, "line": line_idx})
        except (RouterError, OSError):
            continue

    duplicate_ids: list[dict[str, Any]] = [
        {"id": rid, "locations": locs}
        for rid, locs in sorted(id_locations.items())
        if len(locs) > 1
    ]

    agents_path = resolve_primary_agents_path(root)
    try:
        agents_target = agents_path.relative_to(root).as_posix()
    except ValueError:
        agents_target = "AGENTS.md"
    block_exists = False
    block_stale = True
    if agents_path.is_file():
        content = agents_path.read_text(encoding="utf-8")
        has_begin = "<!-- arr:begin" in content
        has_end = "<!-- arr:end -->" in content
        if has_begin and has_end:
            block_exists = True
            match = re.search(r"<!-- arr:begin.*?-->(.*?)<!-- arr:end -->", content, re.DOTALL)
            if match:
                block_body = match.group(1)
                all_found = all(m["id"] in block_body for m in modules_data)
                block_stale = not all_found

    return {
        "project_id": project_id,
        "git_available": git_available,
        "files": files_report,
        "has_uncommitted": any(f["git_state"] in ("modified", "untracked") for f in files_report),
        "has_ignored": any(f["git_state"] == "ignored" for f in files_report),
        "duplicate_ids": duplicate_ids,
        "context_block": {
            "exists": block_exists,
            "stale": block_stale,
            "target": agents_target,
        },
    }


def sync_context(
    project_id: str,
    targets: list[str] | None = None,
    inline: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Inject or update managed context block in discovered or hidden-folder context files."""
    from .requirements import ensure_requirements_meta_files

    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)

    target_list = [t.strip() for t in (targets or ["AGENTS.md"]) if t.strip()]
    targets_updated: list[str] = []
    targets_created: list[str] = []

    resolved_groups: list[list[Path]] = [_resolve_context_target_paths(root, t) for t in target_list]
    primary_candidates = [
        p
        for raw, paths in zip(target_list, resolved_groups, strict=True)
        if _is_primary_agents_name(raw)
        for p in paths
    ]
    cfg_name = project_config_name(root)
    primary_agents_path = resolve_primary_agents_path(root)
    canonical_rel = primary_agents_path.relative_to(root).as_posix()

    full_block = _render_context_block(modules_data, root=root)
    pointer_block = render_pointer_block(cfg_name)
    marker_re = re.compile(r"<!-- arr:begin.*?-->.*?<!-- arr:end -->", re.DOTALL)

    def _inject_block(path: Path, block: str, rel_label: str) -> None:
        if not path.exists():
            if not dry_run:
                atomic_write_text(path, block + "\n")
            targets_created.append(rel_label)
            return

        content = path.read_text(encoding="utf-8")
        has_begin = "<!-- arr:begin" in content
        has_end = "<!-- arr:end -->" in content
        if (has_begin and not has_end) or (has_end and not has_begin):
            raise RouterError(
                f"Marker corrupted in {rel_label}: "
                "found begin without end or vice-versa (MARKER_CORRUPT)."
            )
        if has_begin and has_end:
            new_content = marker_re.sub(block, content)
        else:
            delimiter = "\n\n" if content.endswith("\n") else "\n\n\n"
            new_content = content + delimiter + block + "\n"
        if new_content != content:
            if not dry_run:
                atomic_write_text(path, new_content)
            targets_updated.append(rel_label)

    # Always maintain the single canonical AGENTS.md inside .ctxscribe/
    _inject_block(primary_agents_path, full_block, canonical_rel)

    seen_paths: set[Path] = {primary_agents_path}
    for paths in resolved_groups:
        for target_path in paths:
            if target_path in seen_paths:
                continue
            seen_paths.add(target_path)

            rel_target = target_path.relative_to(root).as_posix()
            block_to_inject = full_block if inline else pointer_block
            _inject_block(target_path, block_to_inject, rel_target)

    block_bytes = len(full_block.encode("utf-8"))
    size_warning = "Block size exceeds 2 KiB recommendation." if block_bytes > 2048 else None

    if not dry_run:
        ensure_requirements_meta_files(project_id)

    return {
        "project_id": project_id,
        "dry_run": dry_run,
        "canonical_agents": canonical_rel,
        "targets_updated": targets_updated,
        "targets_created": targets_created,
        "block_bytes": block_bytes,
        "size_warning": size_warning,
    }
