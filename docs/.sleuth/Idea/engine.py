"""Governance pack engine: render pack templates into .requirement-router/governance/<pack-dir>."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:  # chạy trong package thật
    from ..core import RouterError, safe_path
except ImportError:  # chạy độc lập khi thử nghiệm
    class RouterError(Exception): ...

    def safe_path(root: Path, rel: str) -> Path:
        target = (root.resolve() / rel).resolve()
        target.relative_to(root.resolve())
        return target

PACKS_DIR = Path(__file__).parent / "packs"
GOV_REL = ".requirement-router/governance"
LOCK_NAME = ".arr-lock.json"
TOKEN = re.compile(r"\{\{(\w+)\}\}")
MAX_LINES = 300


@dataclass(frozen=True)
class Planned:
    dest: str  # đường dẫn tương đối so với root dự án (posix)
    content: str
    kind: str  # "seed" = sinh một lần, người dùng sở hữu | "managed" = máy sinh lại được


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _render(text: str, ctx: dict[str, str]) -> str:
    return TOKEN.sub(lambda m: ctx.get(m.group(1), m.group(0)), text)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text.rstrip() + "\n", encoding="utf-8")
    tmp.replace(path)


def load_pack(pack_id: str) -> dict[str, Any]:
    path = PACKS_DIR / pack_id / "pack.json"
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,31}", pack_id) or not path.is_file():
        raise RouterError(f"Unknown governance pack: {pack_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def parse_frontmatter(text: str) -> dict[str, Any]:
    """Tập con an toàn của YAML: `key: value`, `key: [a, b]`, giá trị gấp dòng bằng `>`."""
    m = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        return {}
    data: dict[str, Any] = {}
    key = ""
    for line in m.group(1).splitlines():
        if line[:1] in (" ", "\t") and key:
            data[key] = f"{data[key]} {line.strip()}".strip()
            continue
        k, _, v = line.partition(":")
        key, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            data[key] = [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
        elif v in (">", ">-", "|"):
            data[key] = ""
        else:
            data[key] = v.strip("\"'")
    return data


def plan_pack(pack_id: str, project_id: str, modules: list[dict[str, Any]]) -> list[Planned]:
    pack = load_pack(pack_id)
    tpl_root = PACKS_DIR / pack_id / "templates"
    managed = set(pack.get("managed", []))
    base = f"{GOV_REL}/{pack['dir']}"
    base_ctx = {"project_id": project_id, "pack_id": pack["id"], "pack_version": pack["version"]}
    plan: list[Planned] = []
    for src in sorted(p for p in tpl_root.rglob("*") if p.is_file()):
        rel = src.relative_to(tpl_root).as_posix()
        text = src.read_text(encoding="utf-8")
        kind = "managed" if rel in managed else "seed"
        if "__module__" in rel:
            for m in modules:
                ctx = {
                    **base_ctx,
                    "module_id": m["id"],
                    "module_name": m.get("name", m["id"]),
                    "module_aliases": ", ".join(m.get("aliases", [])),
                }
                plan.append(Planned(f"{base}/{rel.replace('__module__', m['id'])}", _render(text, ctx), kind))
        else:
            plan.append(Planned(f"{base}/{rel}", _render(text, base_ctx), kind))
    rows = "\n".join(f"| `{m['id']}` | {m.get('name', m['id'])} | [domains/{m['id']}/]({m['id']}/context.md) |" for m in modules)
    plan.append(Planned(f"{base}/domains/_modules.md",
        "# Domains (sinh tự động từ modules.json — không sửa tay)\n\n| Module | Tên | Hồ sơ |\n|---|---|---|\n" + rows, "managed"))
    return plan


def apply_plan(root: Path, pack_dir: str, plan: list[Planned], *, dry_run: bool = False,
               overwrite_modified: bool = False) -> dict[str, list[str]]:
    base = f"{GOV_REL}/{pack_dir}"
    lock_path = safe_path(root, f"{base}/{LOCK_NAME}")
    lock: dict[str, str] = json.loads(lock_path.read_text(encoding="utf-8")) if lock_path.is_file() else {}
    res: dict[str, list[str]] = {"created": [], "updated": [], "unchanged": [], "skipped_modified": []}
    for item in plan:
        target = safe_path(root, item.dest)
        new_hash = _sha(item.content.rstrip() + "\n")
        if not target.exists():
            action = "created"
        else:
            cur = _sha(target.read_text(encoding="utf-8"))
            if cur == new_hash:
                action = "unchanged"
            elif item.kind == "managed" or lock.get(item.dest) == cur or overwrite_modified:
                action = "updated"  # managed, hoặc người dùng chưa sửa kể từ lần sinh trước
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


def build_manifest(pack_root: Path, pack: dict[str, Any]) -> dict[str, Any]:
    """Chỉ mục sinh từ frontmatter + cây thư mục. Frontmatter là nguồn sự thật."""
    workflows: dict[str, Any] = {}
    for f in sorted((pack_root / "workflows").glob("*.md")):
        if f.name.startswith("_"):
            continue
        fm = parse_frontmatter(f.read_text(encoding="utf-8"))
        workflows[f.stem] = {"path": f"workflows/{f.name}", **{k: fm.get(k, [] if k in ("triggers", "domains", "capabilities", "inputs") else "")
                              for k in ("description", "triggers", "inputs", "domains", "capabilities", "output")}}
    caps: dict[str, Any] = {}
    cap_root = pack_root / "capabilities"
    for d in sorted(cap_root.iterdir()) if cap_root.is_dir() else []:
        method = d / "method.md"
        if d.is_dir() and method.is_file():
            fm = parse_frontmatter(method.read_text(encoding="utf-8"))
            phase = str(fm.get("phase", "0"))
            caps[d.name] = {"path": f"capabilities/{d.name}/method.md", "phase": int(phase) if phase.isdigit() else 0,
                            "use_when": fm.get("use_when", ""), "not_when": fm.get("not_when", "")}
    dom_root = pack_root / "domains"
    domains = sorted(d.name for d in dom_root.iterdir() if d.is_dir()) if dom_root.is_dir() else []
    return {"schema_version": 1, "pack": pack["id"], "version": pack["version"],
            "workflows": workflows, "capabilities": caps, "domains": domains}


def validate_pack(root: Path, pack_id: str, modules: list[dict[str, Any]]) -> list[dict[str, str]]:
    pack = load_pack(pack_id)
    pack_root = safe_path(root, f"{GOV_REL}/{pack['dir']}")
    if not pack_root.is_dir():
        return [{"level": "error", "path": pack["dir"], "message": "Pack chưa được cài. Chạy: arr governance pack add " + pack_id}]
    issues: list[dict[str, str]] = []
    man = build_manifest(pack_root, pack)
    for name, wf in man["workflows"].items():
        for d in wf["domains"]:
            if d not in man["domains"]:
                issues.append({"level": "error", "path": wf["path"], "message": f"domain không tồn tại: {d}"})
        for c in wf["capabilities"]:
            if c not in man["capabilities"]:
                issues.append({"level": "error", "path": wf["path"], "message": f"capability không tồn tại: {c}"})
        if wf["output"] and not (pack_root / wf["output"]).is_file():
            issues.append({"level": "error", "path": wf["path"], "message": f"template đầu ra không tồn tại: {wf['output']}"})
    for m in modules:
        if m["id"] not in man["domains"]:
            issues.append({"level": "warning", "path": "domains/", "message": f"module '{m['id']}' chưa có domain. Chạy: arr governance sync"})
    link_re = re.compile(r"\]\((?!https?:|mailto:|#)([^)\s]+)\)")
    for md in sorted(pack_root.rglob("*.md")):
        rel = md.relative_to(pack_root).as_posix()
        text = md.read_text(encoding="utf-8")
        if len(text.splitlines()) > MAX_LINES:
            issues.append({"level": "warning", "path": rel, "message": f"file dài hơn {MAX_LINES} dòng, nên tách nhỏ"})
        for link in link_re.findall(text):
            if not (md.parent / link.split("#")[0]).resolve().exists():
                issues.append({"level": "error", "path": rel, "message": f"link hỏng: {link}"})
    return issues


def pack_add(root: Path, project_id: str, modules: list[dict[str, Any]], pack_id: str, *,
             dry_run: bool = False, overwrite_modified: bool = False) -> dict[str, Any]:
    pack = load_pack(pack_id)
    result = apply_plan(root, pack["dir"], plan_pack(pack_id, project_id, modules),
                        dry_run=dry_run, overwrite_modified=overwrite_modified)
    if not dry_run:  # manifest dựa trên đĩa nên chỉ sinh sau khi file đã có
        pack_root = safe_path(root, f"{GOV_REL}/{pack['dir']}")
        manifest = Planned(f"{GOV_REL}/{pack['dir']}/manifest.json",
                           json.dumps(build_manifest(pack_root, pack), indent=2, ensure_ascii=False), "managed")
        for k, v in apply_plan(root, pack["dir"], [manifest]).items():
            result[k].extend(v)
    return {"pack": pack_id, "version": pack["version"], "dry_run": dry_run, **result}
