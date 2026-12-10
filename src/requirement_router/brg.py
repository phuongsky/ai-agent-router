"""Business Rule Governance (BRG 1.0) initialization and status reporting."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ._fsutil import atomic_write_text
from .brg_templates import (
    _BRG_AI_CHECKLIST,
    _BRG_AI_IMPACT,
    _BRG_AI_MASTER,
    _BRG_AI_WORKFLOW,
    _BRG_BUSINESS_RULE_SCHEMA,
    _BRG_CHANGE_REQUEST_SCHEMA,
    _BRG_CHANGE_TEMPLATE_YAML,
    _BRG_IMPACT_REPORT_SCHEMA,
    _BRG_IMPACT_TEMPLATE_YAML,
    _BRG_RULE_TEMPLATE_MD,
    _BRG_RULE_TEMPLATE_YAML,
    _BRG_SCRIPT_ANALYZE_IMPACT,
    _BRG_SCRIPT_CHECK_PROTECTED,
    _BRG_SCRIPT_GENERATE_REPORT,
    _BRG_SCRIPT_VALIDATE_LINKS,
    _BRG_SCRIPT_VALIDATE_RULES,
    _build_br_core_001_md,
    _build_br_core_001_yaml,
    _build_brg_changelog,
    _build_brg_change_policy,
    _build_brg_governance,
    _build_brg_priority,
    _build_brg_readme,
    _build_dbs_readme,
    _build_doc_readme,
    _build_module_rule_md,
    _build_module_rule_yaml,
    _build_rule_index,
    _build_sleuth_readme,
    _build_top_governance_readme,
)
from .registry import CONFIG_NAME, get_modules, get_project


def init_governance(
    project_id: str,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Initialize Business Rule Governance (BRG 1.0) and _base pack."""
    from .governance import engine as gov_engine

    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)

    gov_dir = root / CONFIG_NAME / "governance"
    br_dir = gov_dir / "business-rules"
    existed = br_dir.is_dir() and (br_dir / "GOVERNANCE.md").is_file()

    created_files: list[str] = []

    dirs_to_create = [
        gov_dir / ".sleuth",
        gov_dir / ".doc",
        gov_dir / ".dbs",
        br_dir / "schemas",
        br_dir / "templates",
        br_dir / "changes" / "proposals",
        br_dir / "changes" / "approved",
        br_dir / "changes" / "rejected",
        br_dir / "changelog",
        br_dir / "rules" / "core",
        gov_dir / "scripts" / "brg",
        gov_dir / ".ai" / "brg",
    ]
    for mod in modules_data:
        dirs_to_create.append(br_dir / "rules" / mod["id"])

    if not dry_run:
        for d in dirs_to_create:
            d.mkdir(parents=True, exist_ok=True)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    files_map: dict[Path, str] = {
        gov_dir / "README.md": _build_top_governance_readme(project_id),
        gov_dir / ".sleuth" / "README.md": _build_sleuth_readme(project_id),
        gov_dir / ".doc" / "README.md": _build_doc_readme(project_id),
        gov_dir / ".dbs" / "README.md": _build_dbs_readme(project_id),
        br_dir / "README.md": _build_brg_readme(project_id, modules_data),
        br_dir / "GOVERNANCE.md": _build_brg_governance(project_id),
        br_dir / "RULE-CHANGE-POLICY.md": _build_brg_change_policy(),
        br_dir / "RULE-PRIORITY.md": _build_brg_priority(),
        br_dir / "changelog" / "CHANGELOG.md": _build_brg_changelog(today, modules_data),
        br_dir / "schemas" / "business-rule.schema.json": _BRG_BUSINESS_RULE_SCHEMA,
        br_dir / "schemas" / "change-request.schema.json": _BRG_CHANGE_REQUEST_SCHEMA,
        br_dir / "schemas" / "impact-report.schema.json": _BRG_IMPACT_REPORT_SCHEMA,
        br_dir / "templates" / "rule.template.yaml": _BRG_RULE_TEMPLATE_YAML,
        br_dir / "templates" / "rule.template.md": _BRG_RULE_TEMPLATE_MD,
        br_dir / "templates" / "change.template.yaml": _BRG_CHANGE_TEMPLATE_YAML,
        br_dir / "templates" / "impact.template.yaml": _BRG_IMPACT_TEMPLATE_YAML,
        gov_dir / "scripts" / "brg" / "validate-rules.ps1": _BRG_SCRIPT_VALIDATE_RULES,
        gov_dir / "scripts" / "brg" / "validate-links.ps1": _BRG_SCRIPT_VALIDATE_LINKS,
        gov_dir / "scripts" / "brg" / "check-protected-rules.ps1": _BRG_SCRIPT_CHECK_PROTECTED,
        gov_dir / "scripts" / "brg" / "analyze-impact.ps1": _BRG_SCRIPT_ANALYZE_IMPACT,
        gov_dir / "scripts" / "brg" / "generate-report.ps1": _BRG_SCRIPT_GENERATE_REPORT,
        gov_dir / ".ai" / "brg" / "BRG-MASTER.md": _BRG_AI_MASTER,
        gov_dir / ".ai" / "brg" / "AI-WORKFLOW.md": _BRG_AI_WORKFLOW,
        gov_dir / ".ai" / "brg" / "IMPACT-ANALYSIS.md": _BRG_AI_IMPACT,
        gov_dir / ".ai" / "brg" / "DEVELOPMENT-CHECKLIST.md": _BRG_AI_CHECKLIST,
    }

    core_rule_dir = br_dir / "rules" / "core" / "BR-CORE-001"
    if not dry_run:
        core_rule_dir.mkdir(parents=True, exist_ok=True)
    files_map[core_rule_dir / "rule.yaml"] = _build_br_core_001_yaml(today)
    files_map[core_rule_dir / "rule.md"] = _build_br_core_001_md()

    rules_summary: list[dict[str, str]] = [
        {
            "id": "BR-CORE-001",
            "title": "Platform Core Access Control and Invariant Protection",
            "domain": "Platform",
            "category": "CORE",
            "priority": "CRITICAL",
            "protection": "STRICT",
            "status": "ACTIVE",
            "file": "rules/core/BR-CORE-001/rule.md",
        }
    ]

    for mod in modules_data:
        mid = mod["id"]
        mname = mod.get("name", mid)
        prefix = re.sub(r"[^A-Z0-9]", "", mid.upper())[:3] or "MOD"
        rule_id = f"BR-{prefix}-001"
        mod_rule_dir = br_dir / "rules" / mid / rule_id
        if not dry_run:
            mod_rule_dir.mkdir(parents=True, exist_ok=True)
        files_map[mod_rule_dir / "rule.yaml"] = _build_module_rule_yaml(rule_id, mname, mid, today)
        files_map[mod_rule_dir / "rule.md"] = _build_module_rule_md(rule_id, mname, mid)
        rules_summary.append({
            "id": rule_id,
            "title": f"{mname} Core Invariant and Lifecycle Rule",
            "domain": mname,
            "category": "CORE",
            "priority": "HIGH",
            "protection": "STRICT",
            "status": "ACTIVE",
            "file": f"rules/{mid}/{rule_id}/rule.md",
        })

    files_map[br_dir / "RULE-INDEX.md"] = _build_rule_index(project_id, modules_data, rules_summary)

    for file_path, content in files_map.items():
        if not file_path.exists() or force:
            if not dry_run:
                atomic_write_text(file_path, content.strip() + "\n")
            try:
                rel_p = file_path.relative_to(root).as_posix()
            except ValueError:
                rel_p = str(file_path)
            created_files.append(rel_p)

    base_res = gov_engine.pack_add(
        root,
        project_id,
        modules_data,
        "_base",
        dry_run=dry_run,
        overwrite_modified=force,
    )

    if dry_run:
        status_str = "dry_run"
    else:
        status_str = "already_initialized" if (existed and not force) else "initialized"

    return {
        "status": status_str,
        "dry_run": dry_run,
        "project_id": project_id,
        "governance_dir": str(gov_dir),
        "business_rules_dir": str(br_dir),
        "relative_governance_dir": f"{CONFIG_NAME}/governance",
        "relative_business_rules_dir": f"{CONFIG_NAME}/governance/business-rules",
        "modules": [m["id"] for m in modules_data],
        "created_files": created_files,
        "rules_count": len(rules_summary),
        "base": base_res,
    }


def get_governance_status(project_id: str) -> dict[str, Any]:
    """Inspect Business Rule Governance status and list all configured rules."""
    from .governance import engine as gov_engine

    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)
    gov_dir = root / CONFIG_NAME / "governance"
    br_dir = gov_dir / "business-rules"

    initialized = br_dir.is_dir() and (br_dir / "GOVERNANCE.md").is_file()
    rules_dir = br_dir / "rules"

    discovered_rules: list[dict[str, Any]] = []
    if rules_dir.is_dir():
        for y_path in rules_dir.glob("**/rule.yaml"):
            try:
                text = y_path.read_text(encoding="utf-8")
                rid_m = re.search(r"(?m)^id:\s*(.+)$", text)
                title_m = re.search(r"(?m)^title:\s*(.+)$", text)
                domain_m = re.search(r"(?m)^domain:\s*(.+)$", text)
                category_m = re.search(r"(?m)^category:\s*(.+)$", text)
                priority_m = re.search(r"(?m)^priority:\s*(.+)$", text)
                status_m = re.search(r"(?m)^status:\s*(.+)$", text)
                protection_m = re.search(r"(?m)^\s+level:\s*(.+)$", text)

                try:
                    rel_f = y_path.relative_to(root).as_posix()
                except ValueError:
                    rel_f = str(y_path)

                discovered_rules.append({
                    "id": rid_m.group(1).strip() if rid_m else y_path.parent.name,
                    "title": title_m.group(1).strip() if title_m else "",
                    "domain": domain_m.group(1).strip() if domain_m else "",
                    "category": category_m.group(1).strip() if category_m else "CORE",
                    "priority": priority_m.group(1).strip() if priority_m else "HIGH",
                    "status": status_m.group(1).strip() if status_m else "ACTIVE",
                    "protection": protection_m.group(1).strip() if protection_m else "STRICT",
                    "file": rel_f,
                })
            except Exception:
                continue

    existing_mod_dirs = [
        m["id"] for m in modules_data if (rules_dir / m["id"]).is_dir()
    ]

    packs_status = gov_engine.get_packs_status(root)

    return {
        "project_id": project_id,
        "initialized": initialized,
        "governance_dir": str(gov_dir),
        "business_rules_dir": str(br_dir),
        "relative_governance_dir": f"{CONFIG_NAME}/governance",
        "relative_business_rules_dir": f"{CONFIG_NAME}/governance/business-rules",
        "modules": [m["id"] for m in modules_data],
        "configured_module_rules_dirs": existing_mod_dirs,
        "rules_count": len(discovered_rules),
        "rules": discovered_rules,
        "packs": packs_status["packs"],
        "modified_files": packs_status["modified_files"],
        "skipped_modified_count": packs_status["skipped_modified_count"],
    }
