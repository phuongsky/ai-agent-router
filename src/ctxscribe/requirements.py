"""Requirement classification, storage, search, bundle export, plans, and routing index."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any

from ._fsutil import atomic_write_text, file_lock
from .context_sync import resolve_primary_agents_path
from .registry import (
    CONFIG_NAME,
    MIN_RULE_CONFIDENCE,
    RouterError,
    fingerprint,
    get_modules,
    get_project,
    normalize,
    now_local,
    project_config_name,
    safe_path,
    uses_unified_config,
)

_MIN_CONTAINMENT_TOKENS = 8


def classify(
    project_id: str,
    request_text: str,
    ai_module: str = "",
    ai_type: str = "feature",
) -> dict[str, Any]:
    if not request_text.strip():
        raise RouterError("request_text cannot be empty.")
    project = get_project(project_id)
    modules = get_modules(project)
    haystack = f" {normalize(request_text)} "
    ranked: list[dict[str, Any]] = []

    for module in modules:
        matched = []
        score = 0.0
        for alias in module.get("aliases", []):
            term = normalize(alias)
            if term and f" {term} " in haystack:
                matched.append(alias)
                score += min(0.30, 0.18 + len(term.split()) * 0.05)
        score = min(score, 0.92)
        if ai_module and ai_module.casefold() == module["id"].casefold():
            score = max(score, 0.74)
            matched.append("agent-semantic-selection")
        ranked.append({
            "id": module["id"],
            "name": module.get("name", module["id"]),
            "file": module["file"],
            "score": round(score, 3),
            "matched": matched,
        })

    ranked.sort(key=lambda x: x["score"], reverse=True)
    ai_known = (
        any(ai_module.casefold() == m["id"].casefold() for m in modules) if ai_module else False
    )
    if ai_module and not ai_known:
        return {
            "status": "needs_clarification",
            "reason": f"Unknown module '{ai_module}'.",
            "available_modules": [m["id"] for m in modules],
        }

    top = ranked[0]
    second = ranked[1]["score"] if len(ranked) > 1 else 0.0
    selected = next(
        (m for m in ranked if ai_module and m["id"].casefold() == ai_module.casefold()),
        None,
    )

    if ai_known and selected is not None:
        strongest_other = max((m["score"] for m in ranked if m["id"] != selected["id"]), default=0.0)
        if strongest_other >= 0.55 and strongest_other > selected["score"] + 0.15:
            return {
                "status": "needs_clarification",
                "project_id": project_id,
                "module": None,
                "confidence": round(strongest_other, 2),
                "reason": (
                    "Agent semantic selection conflicts with strong module keyword evidence."
                ),
                "agent_selected_module": selected["id"],
                "rule_suggested_module": top["id"],
                "alternatives": ranked[:3],
            }
        top = selected

    confidence = max(top["score"], 0.74 if ai_known and selected is not None else 0.0)
    second = max((m["score"] for m in ranked if m["id"] != top["id"]), default=0.0)
    ambiguous = confidence < MIN_RULE_CONFIDENCE or (
        second >= 0.55 and confidence - second < 0.12 and not ai_known
    )
    reason = (
        "Agent semantic choice validated against registered modules and local rules."
        if ai_known and not ambiguous
        else ("Rule-based classification." if not ambiguous else "Insufficient or conflicting evidence.")
    )
    return {
        "status": "needs_clarification" if ambiguous else "classified",
        "project_id": project_id,
        "module": None if ambiguous else top["id"],
        "module_name": None if ambiguous else top["name"],
        "target_file": None if ambiguous else top["file"],
        "confidence": round(confidence, 2),
        "matched_aliases": top["matched"],
        "alternatives": ranked[1:3],
        "requirement_type": ai_type,
        "reason": reason,
    }


def _alnum(module_id: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", module_id.upper()) or "GEN"


def _id_prefix(module_id: str, all_module_ids: list[str] | None = None) -> str:
    """3-letter ID prefix (backward compatible); lengthened only when modules would collide."""
    mine = _alnum(module_id)
    short = mine[:3]
    others = [_alnum(m) for m in (all_module_ids or []) if m.casefold() != module_id.casefold()]
    if not any(o[:3] == short for o in others):
        return short
    for length in range(4, len(mine) + 1):
        if not any(o[:length] == mine[:length] for o in others):
            return mine[:length]
    return mine + hashlib.sha1(module_id.casefold().encode("utf-8")).hexdigest()[:3].upper()


def _next_id(text: str, prefix: str, legacy_prefix: str = "") -> str:
    """Next REQ id; also counts legacy 3-letter-prefix ids so numbering never goes backwards."""
    prefixes = {prefix, legacy_prefix} - {""}
    numbers = [
        int(x)
        for pf in prefixes
        for x in re.findall(rf"(?m)^## REQ-{re.escape(pf)}-(\d{{4,}})\b", text)
    ]
    return f"REQ-{prefix}-{max(numbers, default=0) + 1:04d}"


def _is_contained_duplicate(request_text: str, current: str) -> bool:
    """Substring match counts as a duplicate only for sufficiently long requests."""
    needle = normalize(request_text)
    return len(needle.split()) >= _MIN_CONTAINMENT_TOKENS and needle in normalize(current)


def save_requirement(
    project_id: str,
    request_text: str,
    ai_module: str,
    title: str = "",
    description: str = "",
    ai_type: str = "feature",
    acceptance_criteria: list[str] | None = None,
    related_modules: list[str] | None = None,
) -> dict[str, Any]:
    project = get_project(project_id)
    classification = classify(project_id, request_text, ai_module, ai_type)
    if classification["status"] != "classified":
        return classification

    modules = get_modules(project)
    module = next(m for m in modules if m["id"].casefold() == classification["module"].casefold())
    allowed = {m["id"] for m in modules}
    related = [m for m in (related_modules or []) if m in allowed and m != module["id"]]
    root = Path(project["root"])
    target = safe_path(root, module["file"])
    target.parent.mkdir(parents=True, exist_ok=True)

    with file_lock(root / project_config_name(root) / "requirements"):
        fp = fingerprint(request_text)
        marker = f"<!-- arr-fingerprint:{fp} -->"
        current = (
            target.read_text(encoding="utf-8")
            if target.exists()
            else f"# {module.get('name', module['id'])} Requirements\n"
        )
        if marker in current:
            return {
                "status": "duplicate",
                "project_id": project_id,
                "module": module["id"],
                "file": str(target),
                "fingerprint": fp,
                "message": "Exact request already saved.",
            }

        if _is_contained_duplicate(request_text, current):
            return {
                "status": "possible_duplicate",
                "project_id": project_id,
                "module": module["id"],
                "file": str(target),
                "fingerprint": fp,
                "message": "Similar source text found; no write performed.",
            }

        legacy = re.sub(r"[^A-Z0-9]", "", module["id"].upper())[:3] or "GEN"
        req_id = _next_id(current, _id_prefix(module["id"], [m["id"] for m in modules]), legacy)
        clean_title = (title or request_text.strip().splitlines()[0])[:160]
        criteria = acceptance_criteria or ["Clarify measurable acceptance criteria."]
        criteria_md = "\n".join(f"- [ ] {item.strip()}" for item in criteria if item.strip())
        if not criteria_md:
            criteria_md = "- [ ] Clarify measurable acceptance criteria."
        related_text = ", ".join(related) if related else "None"
        quoted = "\n".join("> " + line for line in request_text.strip().splitlines())
        block = f"""

{marker}
## {req_id}: {clean_title}

- **Created:** {now_local()}
- **Project:** {project_id}
- **Module:** {module['id']}
- **Type:** {ai_type}
- **Status:** Pending
- **Related modules:** {related_text}

### Description
{description.strip() or request_text.strip()}

### Acceptance Criteria
{criteria_md}

### Original Request
{quoted}

---
"""
        atomic_write_text(target, current.rstrip() + block)
        plan_info = generate_or_update_analysis_plan(project_id, module["id"])
        meta_info = ensure_requirements_meta_files(project_id)
        res: dict[str, Any] = {
            "status": "saved",
            "project_id": project_id,
            "module": module["id"],
            "requirement_id": req_id,
            "file": str(target),
            "analysis_plan_file": plan_info["file"],
            "fingerprint": fp,
            "classification_confidence": classification["confidence"],
        }
        if meta_info.get("index_file"):
            res["index_file"] = meta_info["index_file"]
        if meta_info.get("routing_file"):
            res["routing_rules_file"] = meta_info["routing_file"]
        return res


def search_requirements(project_id: str, query: str, limit: int = 20) -> dict[str, Any]:
    project = get_project(project_id)
    root = Path(project["root"])
    needle = normalize(query)
    results = []
    for module in get_modules(project):
        path = safe_path(root, module["file"])
        if not path.is_file():
            continue
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if needle and needle in normalize(line):
                results.append({
                    "module": module["id"],
                    "file": str(path),
                    "line": line_no,
                    "text": line.strip(),
                })
                if len(results) >= max(1, min(limit, 100)):
                    return {"results": results}
    return {"results": results}


def export_requirements(
    project_id: str,
    bundle: bool = True,
    output_path: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Export all module requirements into a consolidated markdown document."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)

    if output_path:
        dest_path = safe_path(root, output_path)
    else:
        cfg_name = project_config_name(root)
        if uses_unified_config(root):
            dest_path = root / cfg_name / "_generated" / "requirements-bundle.md"
        else:
            dest_path = root / cfg_name / "export" / "requirements-bundle.md"

    pname = project.get("name", project_id)
    lines: list[str] = [
        f"# Requirements Bundle — {pname}",
        "",
        f"> Generated on {now_local()} by AI Requirement Router.",
        "",
        "## Table of Contents",
        "",
    ]

    for m in sorted(modules_data, key=lambda x: x["id"]):
        mid = m["id"]
        mname = m.get("name", mid)
        lines.append(f"- [{mname} (#{mid})](#module-{mid})")

    lines.append("")
    total_req_count = 0
    req_header_re = re.compile(r"^##\s+(REQ-[A-Za-z0-9]+-\d+)", re.MULTILINE)

    for m in sorted(modules_data, key=lambda x: x["id"]):
        mid = m["id"]
        mname = m.get("name", mid)
        mfile = m.get("file", "")
        lines.append(f'<a id="module-{mid}"></a>')
        lines.append(f"## Module: {mname} (`{mid}`)")
        lines.append(f"*File source: `{mfile}`*")
        lines.append("")

        full_path = safe_path(root, mfile)
        if full_path.is_file():
            content = full_path.read_text(encoding="utf-8").strip()
            if content:
                req_count = len(req_header_re.findall(content))
                total_req_count += req_count
                lines.append(content)
            else:
                lines.append("*No requirements recorded in this module yet.*")
        else:
            lines.append("*Module requirement file does not exist yet.*")
        lines.append("")
        lines.append("---")
        lines.append("")

    bundle_text = "\n".join(lines)

    if not dry_run:
        atomic_write_text(dest_path, bundle_text)

    try:
        rel_output = dest_path.relative_to(root).as_posix()
    except ValueError:
        rel_output = str(dest_path)

    return {
        "project_id": project_id,
        "dry_run": dry_run,
        "output_file": rel_output,
        "modules_exported": len(modules_data),
        "requirements_count": total_req_count,
        "total_bytes": len(bundle_text.encode("utf-8")),
    }


def get_analysis_plan_path(requirement_file_path: str | Path) -> str:
    path_str = str(requirement_file_path).replace("\\", "/")
    if path_str.endswith("-analysis-plan.md"):
        return path_str
    if path_str.endswith(".md"):
        return path_str[:-3] + "-analysis-plan.md"
    return f"{path_str}-analysis-plan.md"


def parse_requirements_from_markdown(content: str) -> list[dict[str, Any]]:
    reqs: list[dict[str, Any]] = []
    blocks = re.split(r"(?m)^(?=##\s+REQ-[A-Z0-9]+-\d+:)", content)
    for b in blocks:
        m = re.match(r"##\s+(REQ-[A-Z0-9]+-\d+):\s*(.*?)\n", b)
        if not m:
            continue
        req_id = m.group(1).strip()
        title = m.group(2).strip()
        type_m = re.search(r"-\s+\*\*Type:\*\*\s*(.*?)\n", b)
        status_m = re.search(r"-\s+\*\*Status:\*\*\s*(.*?)\n", b)
        related_m = re.search(r"-\s+\*\*Related modules:\*\*\s*(.*?)\n", b)
        created_m = re.search(r"-\s+\*\*Created:\*\*\s*(.*?)\n", b)

        crit_part = re.search(r"### Acceptance Criteria\n(.*?)(?=\n###|\Z)", b, re.DOTALL)
        criteria: list[str] = []
        if crit_part:
            for line in crit_part.group(1).splitlines():
                cl = line.strip()
                if cl.startswith("- [ ] ") or cl.startswith("- [x] "):
                    criteria.append(cl[6:].strip())

        reqs.append({
            "id": req_id,
            "title": title,
            "type": type_m.group(1).strip() if type_m else "feature",
            "status": status_m.group(1).strip() if status_m else "Pending",
            "related": related_m.group(1).strip() if related_m else "None",
            "created": created_m.group(1).strip() if created_m else "",
            "criteria": criteria,
        })
    return reqs


def generate_or_update_analysis_plan(project_id: str, module_id: str) -> dict[str, Any]:
    """Generate or update requirement-analysis-plan.md corresponding to a module requirement file."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)
    module = next((m for m in modules_data if m["id"].casefold() == module_id.casefold()), None)
    if not module:
        raise RouterError(f"Module '{module_id}' not found in project '{project_id}'.")

    req_file_rel = module.get("file", "")
    if not req_file_rel:
        raise RouterError(f"Module '{module_id}' does not have a designated file path.")

    req_full_path = safe_path(root, req_file_rel)
    plan_file_rel = get_analysis_plan_path(req_file_rel)
    plan_full_path = safe_path(root, plan_file_rel)
    plan_full_path.parent.mkdir(parents=True, exist_ok=True)

    req_file_created = False
    if not req_full_path.is_file():
        req_full_path.parent.mkdir(parents=True, exist_ok=True)
        mid = module["id"]
        mod_name_tmp = module.get("name", mid)
        req_template = (
            f"# {mod_name_tmp} Requirements\n\n"
            "*No requirements recorded yet. "
            f"Use `ctxscribe save --module {mid}` to add requirements.*\n"
        )
        atomic_write_text(req_full_path, req_template)
        req_file_created = True

    req_content = req_full_path.read_text(encoding="utf-8")
    requirements = parse_requirements_from_markdown(req_content)

    existed = plan_full_path.is_file()
    existing_content = plan_full_path.read_text(encoding="utf-8") if existed else ""

    custom_notes_match = re.search(
        r"(?m)^((?:##\s+[5-9]\.|###?\s+(?:Custom|Additional|Implementation|Notes)).*)$",
        existing_content,
        re.DOTALL,
    )
    custom_notes = custom_notes_match.group(1).strip() if custom_notes_match else ""

    checked_items: set[str] = set()
    if existed:
        for match in re.finditer(r"(?m)^-\s+\[x\]\s+(\[REQ-[A-Z0-9]+-\d+\].*)$", existing_content):
            checked_items.add(match.group(1).strip())

    table_status_map: dict[str, str] = {}
    if existed:
        for match in re.finditer(
            r"(?m)^\|\s*(REQ-[A-Z0-9]+-\d+)\s*\|[^|]*\|[^|]*\|\s*([^|]+?)\s*\|",
            existing_content,
        ):
            table_status_map[match.group(1).strip()] = match.group(2).strip()

    mod_name = module.get("name", module["id"])
    req_file_basename = Path(req_file_rel).name

    lines: list[str] = [
        f"# {mod_name} — Requirement Analysis & Implementation Plan",
        "",
        f"- **Project:** {project_id}",
        f"- **Module:** {module['id']}",
        f"- **Requirement File:** [{req_file_basename}]({req_file_basename})",
        f"- **Last Updated:** {now_local()}",
        f"- **Total Requirements:** {len(requirements)}",
        "",
        "---",
        "",
        "## 1. Executive Analysis & Domain Scope",
        f"- **Domain:** {mod_name}",
        "- **Target Actors:** Users, System Administrators",
        f"- **Core Workflows:** Managing {mod_name.lower()} lifecycle, validations, and operations.",
        "",
        "---",
        "",
        "## 2. Requirement Breakdown",
        "",
        "| ID | Title | Type | Status | Related |",
        "|---|---|---|---|---|",
    ]

    if requirements:
        for r in requirements:
            r_id = r["id"]
            title = r["title"]
            rtype = r["type"]
            status = table_status_map.get(r_id, r["status"] or "Pending")
            related = r["related"]
            lines.append(f"| {r_id} | {title} | {rtype} | {status} | {related} |")
    else:
        lines.append("| — | *No requirements recorded yet* | — | — | — |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. Architecture & Technical Impact",
        f"- **Data Models / Schema:** Schema definitions and migrations for `{module['id']}`.",
        "- **Services / Logic:** Business domain rules, validations, and service operations.",
        "- **API / Controllers:** REST / RPC endpoints, request validations, and response envelopes.",
        "- **UI / Frontend:** Component views, interactive controls, and error states.",
        "- **Security / Permissions:** Access controls, role-based authorization, and audit logs.",
        "",
        "---",
        "",
        "## 4. Implementation Phases & Checklist",
        "",
        "### Phase 1: Specifications & Database",
        f"<!-- Schema definitions and migrations for {mod_name} -->",
        "",
        "### Phase 2: Core Domain Logic & Services",
        f"<!-- Business validations and domain services for {mod_name} -->",
        "",
        "### Phase 3: UI & API Integration",
        f"<!-- Endpoints, forms, and client views for {mod_name} -->",
        "",
        "### Phase 4: Acceptance Verification & Testing",
    ])

    if requirements:
        for r in requirements:
            lines.append("")
            lines.append(f"#### {r['id']}: {r['title']}")
            if r["criteria"]:
                for crit in r["criteria"]:
                    item_key = f"[{r['id']}] {crit}"
                    box = "[x]" if item_key in checked_items else "[ ]"
                    lines.append(f"- {box} {item_key}")
            else:
                item_key = f"[{r['id']}] Verify requirement criteria"
                box = "[x]" if item_key in checked_items else "[ ]"
                lines.append(f"- {box} {item_key}")
    else:
        lines.append("- [ ] Verify initial module requirements when defined.")

    if custom_notes:
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append(custom_notes)

    lines.append("")
    plan_text = "\n".join(lines)
    atomic_write_text(plan_full_path, plan_text)

    try:
        rel_plan = plan_full_path.relative_to(root).as_posix()
    except ValueError:
        rel_plan = plan_file_rel

    try:
        rel_req = req_full_path.relative_to(root).as_posix()
    except ValueError:
        rel_req = req_file_rel

    ensure_requirements_meta_files(project_id)

    return {
        "status": "updated" if existed else "created",
        "project_id": project_id,
        "module": module["id"],
        "requirement_file": str(req_full_path),
        "relative_requirement_file": rel_req,
        "requirement_file_created": req_file_created,
        "file": str(plan_full_path),
        "relative_file": rel_plan,
        "requirements_count": len(requirements),
    }


def generate_all_analysis_plans(project_id: str) -> dict[str, Any]:
    """Generate or update analysis plans for all registered modules in a project."""
    project = get_project(project_id)
    modules_data = get_modules(project)
    plans: list[dict[str, Any]] = []
    for mod in modules_data:
        res = generate_or_update_analysis_plan(project_id, mod["id"])
        plans.append(res)
    ensure_requirements_meta_files(project_id)
    return {
        "project_id": project_id,
        "plans": plans,
    }


def generate_requirements_index(project_id: str) -> dict[str, Any]:
    """Generate or update the Master Index (_index.md) in .ctxscribe/requirements."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    cfg_name = project_config_name(root)
    req_dir = root / cfg_name / "requirements"
    if not req_dir.is_dir():
        raise RouterError(f"Requirements directory does not exist for project '{project_id}'.")

    modules_data = get_modules(project)
    all_reqs: list[dict[str, Any]] = []
    module_stats: list[dict[str, Any]] = []

    total_pending = 0
    total_in_progress = 0
    total_completed = 0

    for mod in modules_data:
        mid = mod["id"]
        mname = mod.get("name", mid)
        mfile_rel = mod.get("file", f"{cfg_name}/requirements/{mid}/{mid}-requirement.md")
        mfile_full = safe_path(root, mfile_rel)
        prefix = _id_prefix(mid, [m["id"] for m in modules_data])

        reqs: list[dict[str, Any]] = []
        if mfile_full.is_file():
            content = mfile_full.read_text(encoding="utf-8")
            reqs = parse_requirements_from_markdown(content)

        m_pending = sum(1 for r in reqs if r.get("status", "").casefold() == "pending")
        m_in_prog = sum(
            1
            for r in reqs
            if r.get("status", "").casefold() in ("in progress", "in_progress", "inprogress")
        )
        m_completed = sum(
            1 for r in reqs if r.get("status", "").casefold() in ("completed", "done")
        )
        m_other = len(reqs) - (m_pending + m_in_prog + m_completed)
        if m_other > 0:
            m_pending += m_other

        total_pending += m_pending
        total_in_progress += m_in_prog
        total_completed += m_completed

        try:
            rel_to_req = mfile_full.relative_to(req_dir).as_posix()
        except ValueError:
            rel_to_req = mfile_rel

        for r in reqs:
            r_copy = dict(r)
            r_copy["module_id"] = mid
            r_copy["module_rel_path"] = rel_to_req
            all_reqs.append(r_copy)

        status_icon = "🟢 Hoạt động" if len(reqs) > 0 else "⚪ Chưa có yêu cầu"
        module_stats.append({
            "id": mid,
            "name": mname,
            "prefix": prefix,
            "file": rel_to_req,
            "pending": m_pending,
            "in_progress": m_in_prog,
            "completed": m_completed,
            "total": len(reqs),
            "status": status_icon,
        })

    total_reqs = len(all_reqs)
    today = now_local()

    def _req_sort_key(r: dict[str, Any]) -> str:
        id_str = r.get("id", "")
        num_m = re.search(r"(\d+)$", id_str)
        num_part = int(num_m.group(1)) if num_m else 0
        return f"{r.get('created', '')}_{num_part:06d}"

    sorted_reqs = sorted(all_reqs, key=_req_sort_key, reverse=True)
    recent_reqs = sorted_reqs[:25]

    lines: list[str] = [
        "# AI Requirement Router — Bảng Chỉ Mục Tổng Hợp (Master Index)",
        "",
        f"> **Tài liệu chỉ mục:** `{cfg_name}/requirements/_index.md`  ",
        f"> **Dự án:** `{project_id}`  ",
        f"> **Cập nhật lần cuối:** {today}  ",
        "> **Tự động đồng bộ bởi:** AI Requirement Router (`arr`)  ",
        "",
        "---",
        "",
        "## 1. Thống Kê Tổng Quan Hệ Thống",
        "",
        "| Chỉ Số | Số Lượng | Ghi Chú |",
        "|---|:---:|---|",
        (
            f"| **Tổng số Module nghiệp vụ** | **{len(modules_data)}** | "
            f"{', '.join(m['id'] for m in modules_data)} |"
        ),
        f"| **Tổng số Yêu cầu (Requirements)** | **{total_reqs}** | Toàn bộ các module |",
        f"| **Chờ xử lý (Pending)** | **{total_pending}** | Yêu cầu mới ghi nhận |",
        f"| **Đang thực hiện (In Progress)** | **{total_in_progress}** | Đang trong phiên làm việc |",
        f"| **Đã hoàn thành (Completed)** | **{total_completed}** | Đã triển khai và test xong |",
        "",
        "---",
        "",
        "## 2. Bảng Theo Dõi Chi Tiết Từng Module",
        "",
        (
            "| Module | Tiền tố | Đường dẫn file lưu trữ | Pending | "
            "In Progress | Completed | Tổng REQ | Trạng thái Module |"
        ),
        "|---|:---:|---|:---:|:---:|:---:|:---:|:---:|",
    ]

    for ms in module_stats:
        lines.append(
            f"| **{ms['id']}** | `{ms['prefix']}` | [`{ms['file']}`]({ms['file']}) | "
            f"{ms['pending']} | {ms['in_progress']} | {ms['completed']} | "
            f"{ms['total']} | {ms['status']} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Lịch Sử Yêu Cầu Gần Nhất (Recent Requirements)",
        "",
        "| Mã REQ | Tiêu đề | Module | Ngày ghi nhận | Trạng thái | Chi tiết |",
        "|---|---|:---:|:---:|:---:|---|",
    ])

    if recent_reqs:
        for r in recent_reqs:
            st = r.get("status", "Pending")
            st_lower = st.casefold()
            if st_lower in ("completed", "done"):
                badge = "✅ `Completed`"
            elif st_lower in ("in progress", "in_progress", "inprogress"):
                badge = "🔄 `In Progress`"
            else:
                badge = "⏳ `Pending`"
            created_str = r.get("created", "") or today[:10]
            lines.append(
                f"| **{r['id']}** | {r['title']} | `{r['module_id']}` | "
                f"{created_str} | {badge} | [{r['id']}]({r['module_rel_path']}) |"
            )
    else:
        lines.append("| — | *Chưa có yêu cầu nào được ghi nhận* | — | — | — | — |")

    agents_target = resolve_primary_agents_path(root)
    rel_agents = os.path.relpath(agents_target, req_dir).replace("\\", "/")
    lines.extend([
        "",
        "---",
        "",
        "## 4. Tài Liệu Hướng Dẫn & Cấu Hình",
        "",
        "- 🧭 [Từ điển quy tắc định tuyến & Hướng dẫn tự động ghi yêu cầu](_routing-rules.md)",
        (
            "- 📋 [Quy tắc quản trị nghiệp vụ (Business Rule Governance)]"
            "(../governance/business-rules/README.md)"
        ),
        f"- 🤖 [Chỉ thị AI Agent (.agents/requirement-router hoặc AGENTS.md)]({rel_agents})",
        "",
    ])

    out_dir = (root / cfg_name / "_generated") if uses_unified_config(root) else req_dir
    index_file = out_dir / "_index.md"
    existed = index_file.is_file()
    atomic_write_text(index_file, "\n".join(lines))

    try:
        rel_index = index_file.relative_to(root).as_posix()
    except ValueError:
        rel_index = f"{cfg_name}/_generated/_index.md" if uses_unified_config(root) else f"{cfg_name}/requirements/_index.md"

    return {
        "status": "updated" if existed else "created",
        "file": str(index_file),
        "relative_file": rel_index,
        "total_requirements": total_reqs,
        "pending": total_pending,
        "in_progress": total_in_progress,
        "completed": total_completed,
    }


def generate_routing_rules(project_id: str) -> dict[str, Any]:
    """Generate or update _routing-rules.md inside .ctxscribe/requirements."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    cfg_name = project_config_name(root)
    req_dir = root / cfg_name / "requirements"
    if not req_dir.is_dir():
        raise RouterError(f"Requirements directory does not exist for project '{project_id}'.")

    modules_data = get_modules(project)

    lines: list[str] = [
        "# AI Requirement Router — Từ Điển Định Tuyến & Cơ Chế Tự Động Ghi Yêu Cầu",
        "",
        f"> **Tài liệu cấu hình & chỉ thị:** `{cfg_name}/requirements/_routing-rules.md`  ",
        f"> **Dự án:** `{project_id}`  ",
        "> **Phiên bản:** 2.0  ",
        f"> **Cập nhật:** {now_local()}  ",
        (
            "> **Mục đích:** Cung cấp từ điển thực thể (Entity Dictionary), từ khóa nhận diện "
            "đa ngôn ngữ, quy tắc phân loại 4 chiều (*Entity, Module, Feature, Type*) và "
            "**Cơ chế Tự Động Ghi Yêu Cầu (Autonomous Capture)** cho các AI Agent "
            "(Antigravity, Cursor, Claude Code, Codex, v.v.) trong các phiên chat.  "
        ),
        "",
        "---",
        "",
        "## ⚡ CHỈ THỊ QUAN TRỌNG DÀNH CHO AI AGENT: TỰ ĐỘNG GHI YÊU CẦU TRONG PHIÊN CHAT",
        "",
        "> **NGUYÊN TẮC BẮT BUỘC (ZERO-PROMPT AUTONOMOUS CAPTURE):**  ",
        (
            "> Khi người dùng chat, thảo luận, đề cập hoặc mô tả bất kỳ yêu cầu phần mềm / "
            "tính năng mới / chỉnh sửa giao diện / quy tắc nghiệp vụ / báo cáo lỗi (bug):"
        ),
        "> ",
        "> 1. **TỰ ĐỘNG PHÂN LOẠI & GHI NGAY VÀO FILE (AUTO-SAVE):**  ",
        (
            ">    AI Agent phải ngay lập tức phân tích ngữ cảnh, xác định module thích hợp và "
            "tự động gọi công cụ lưu yêu cầu (`ctxscribe save --module <mod> ...`)."
        ),
        "> ",
        "> 2. **TUYỆT ĐỐI KHÔNG HỎI XIN PHÉP NGƯỜI DÙNG ĐỂ CHẠY `ctxscribe save`:**  ",
        ">    - **KHÔNG ĐƯỢC HỎI:** *\"Tôi có thể chạy lệnh `ctxscribe save` không?\"*  ",
        ">    - **KHÔNG ĐƯỢC** in ra câu lệnh `ctxscribe save` rồi chờ người dùng phê duyệt.  ",
        ">    - **HÃY THỰC THI NGAY** `ctxscribe save`, rồi báo mã REQ-ID, module, đường dẫn file.",
        "> ",
        "> 3. **KHI NÀO MỚI ĐƯỢC HỎI NGƯỜI DÙNG?**  ",
        (
            ">    Chỉ dừng lại hỏi khi yêu cầu quá mơ hồ, độ tin cậy < 70% "
            "(`status == \"needs_clarification\"`), hoặc phát hiện trùng lặp hoàn toàn."
        ),
        "",
        "---",
        "",
        "## 1. Nguyên Tắc Phân Loại 4 Chiều (Classification Dimensions)",
        "",
        "1. **Entity:** Đối tượng dữ liệu trọng tâm (`Student`, `Teacher`, `Class`, `Payment`).",
        "2. **Module:** Module đích sở hữu tính năng hoặc màn hình tương tác.",
        "3. **Feature:** Tính năng cụ thể thuộc module (`StudentList`, `CreateTeacher`).",
        "4. **Requirement Type:** `ui`, `feature`, `bug`, `rule`, `report`, "
        "`permission`, `integration`.",
        "",
        "---",
        "",
        "## 2. Bảng Ánh Xạ Module & Từ Điển Nhận Diện (Routing Dictionary)",
        "",
        (
            "| Module | Tiền tố ID | Thư mục & File đích | "
            "Từ khóa nhận diện tiếng Việt & tiếng Anh (Aliases) |"
        ),
        "|---|---|---|---|",
    ]

    for mod in modules_data:
        mid = mod["id"]
        mname = mod.get("name", mid)
        mfile_rel = mod.get("file", f"{cfg_name}/requirements/{mid}/{mid}-requirement.md")
        prefix = _id_prefix(mid, [m["id"] for m in modules_data])
        aliases = mod.get("aliases", [])
        aliases_str = ", ".join(aliases) if aliases else mname
        lines.append(f"| **{mid}** | `{prefix}` | `{mfile_rel}` | {aliases_str} |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. Quy Tắc Giải Quyết Xung Đột & Đa Module (Cross-cutting Rules)",
        "",
        "1. **Ưu tiên Module/Màn hình chính:** Module quản lý màn hình/dữ liệu chính "
        "làm Primary Module; các module ảnh hưởng đưa vào `--related`.",
        "2. **Ngưỡng tin cậy:** $\\ge 70\\%$ tự động lưu ngay; $< 70\\%$ hỏi làm rõ 1 câu.",
        "3. **Safety boundary:** Không capture câu hỏi giải thích hay thảo luận ngoài dự án.",
        "",
        "---",
        "",
        "## 4. Định Dạng JSON Phân Loại Chuẩn (Classification Schema)",
        "",
        "```json",
        "{",
        '  "entity": "Student",',
        '  "module": "students",',
        '  "module_prefix": "STU",',
        '  "feature": "Student List",',
        '  "type": "ui",',
        f'  "target_file": "{cfg_name}/requirements/students/student-requirement.md",',
        '  "related_modules": [],',
        '  "title": "Thêm cột ngày sinh vào danh sách học viên",',
        '  "description": "Bổ sung cột ngày sinh và bộ lọc chi nhánh",',
        '  "acceptance_criteria": [',
        '    "Hiển thị cột Ngày sinh định dạng dd/MM/yyyy",',
        '    "Bộ lọc chi nhánh hoạt động chính xác"',
        "  ],",
        '  "raw_chat": "Danh sách học viên: hãy thêm cột ngày sinh và lọc theo chi nhánh",',
        '  "confidence": 0.95',
        "}",
        "```",
        "",
    ])

    out_dir = (root / cfg_name / "_generated") if uses_unified_config(root) else req_dir
    routing_file = out_dir / "_routing-rules.md"
    existed = routing_file.is_file()
    atomic_write_text(routing_file, "\n".join(lines))

    try:
        rel_routing = routing_file.relative_to(root).as_posix()
    except ValueError:
        rel_routing = f"{cfg_name}/_generated/_routing-rules.md" if uses_unified_config(root) else f"{cfg_name}/requirements/_routing-rules.md"

    return {
        "status": "updated" if existed else "created",
        "file": str(routing_file),
        "relative_file": rel_routing,
        "modules_count": len(modules_data),
    }


def ensure_requirements_meta_files(
    project_id: str,
    create_if_missing: bool = False,
) -> dict[str, Any]:
    """Generate/update _index.md and _routing-rules.md when requirements directory exists."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    cfg_name = project_config_name(root)
    req_dir = root / cfg_name / "requirements"
    if not req_dir.is_dir():
        if create_if_missing:
            req_dir.mkdir(parents=True, exist_ok=True)
        else:
            return {
                "status": "skipped",
                "reason": "requirements directory does not exist yet",
            }
    idx = generate_requirements_index(project_id)
    rout = generate_routing_rules(project_id)
    return {
        "status": "generated",
        "project_id": project_id,
        "index_file": idx["file"],
        "relative_index_file": idx["relative_file"],
        "routing_file": rout["file"],
        "relative_routing_file": rout["relative_file"],
        "total_requirements": idx["total_requirements"],
    }
