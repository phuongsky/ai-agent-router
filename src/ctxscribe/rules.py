"""``ctxscribe governance add-rule``: scaffold a new BRG business rule from the templates."""
from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ._fsutil import atomic_write_text
from .registry import CONFIG_NAME, InvalidConfiguration, RouterError

PRIORITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
CATEGORIES = ("CORE", "PROCESS", "CONFIG", "TECH")
STATUSES = ("DRAFT", "ACTIVE", "DEPRECATED", "RETIRED")
PROTECTIONS = ("STRICT", "CONTROLLED", "FLEXIBLE")

CORE_MODULE = "core"
_SAFE_PLAIN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9 _.,()/+\-]*")
_INDEX_ROW = re.compile(r"(?m)^\| \*\*BR-[A-Z0-9]+-\d{3,}\*\* \|.*$")


def yaml_scalar(value: str) -> str:
    """Render ``value`` as a YAML scalar: plain when trivially safe, JSON-quoted otherwise."""
    value = " ".join(value.split())
    if _SAFE_PLAIN.fullmatch(value) and value.lower() not in {"true", "false", "null", "yes", "no"}:
        return value
    return json.dumps(value, ensure_ascii=False)


def yaml_unquote(value: str) -> str:
    """Inverse of :func:`yaml_scalar` for the double-quoted form."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            decoded = json.loads(value)
        except ValueError:
            return value[1:-1]
        return str(decoded)
    return value


def domain_code(module_id: str) -> str:
    """``order-items`` -> ``ORDERITEMS`` (the ``<DOMAIN>`` part of ``BR-<DOMAIN>-001``)."""
    code = re.sub(r"[^A-Za-z0-9]", "", module_id).upper()
    if not code:
        raise InvalidConfiguration(f"Cannot derive a rule domain code from module {module_id!r}")
    return code


def next_rule_id(rules_dir: Path, code: str) -> str:
    """Return the next free ``BR-<code>-NNN`` id by scanning every rules/**/ directory."""
    pattern = re.compile(rf"BR-{re.escape(code)}-(\d{{3,}})")
    highest = 0
    if rules_dir.is_dir():
        for path in rules_dir.rglob("BR-*"):
            match = pattern.fullmatch(path.name)
            if match:
                highest = max(highest, int(match.group(1)))
    return f"BR-{code}-{highest + 1:03d}"


def _bullets(items: list[str], indent: str = "  ") -> str:
    return "\n".join(f"{indent}- {yaml_scalar(i)}" for i in items)


def build_rule_yaml(
    *,
    rule_id: str,
    title: str,
    domain: str,
    module_name: str,
    scope: str,
    category: str,
    priority: str,
    status: str,
    protection: str,
    description: str,
    constraints: list[str],
    today: str,
) -> str:
    desc = " ".join(description.split()) or "TODO: describe the intent and domain constraints."
    cons = constraints or ["TODO: add the mandatory invariant(s) of this rule."]
    return f"""id: {rule_id}
title: {yaml_scalar(title)}
version: 1.0.0
domain: {yaml_scalar(domain)}
scope: {scope}
category: {category}
priority: {priority}
status: {status}

protection:
  level: {protection}
  allow_override: false
  approval_required: true

description: >
  {desc}

business_constraints:
{_bullets(cons)}

preconditions:
  - TODO: prerequisite conditions before the action.

postconditions:
  - TODO: guaranteed system state after a successful action.

implementation:
  modules:
    - {yaml_scalar(module_name)}
  services: []
  entities: []

dependencies:
  rules:
    - BR-CORE-001
  modules:
    - Core

tests:
  required: true
  test_ids:
    - {rule_id}-T01
    - {rule_id}-T02

ownership:
  business_owner: BusinessManager
  technical_owner: TechnicalLead

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "{today}"
  created_by: ctxscribe
  last_updated: "{today}"
  tags:
    - business-rule
    - {module_name.lower().replace(" ", "-")}
"""


def build_rule_md(
    *,
    rule_id: str,
    title: str,
    module_name: str,
    description: str,
    constraints: list[str],
) -> str:
    statement = " ".join(description.split()) or "TODO: precise, unambiguous definition of the rule."
    cons = "\n".join(f"- {c}" for c in constraints) or "- TODO: constraint that must never be bypassed."
    return f"""# {rule_id}
## {title}

### 1. Business Objective
TODO: why this rule exists and what value it protects.

### 2. Business Rule Statement
{statement}

### 3. Mandatory Constraints
{cons}

### 4. Allowed Operations
- TODO

### 5. Forbidden Operations
- TODO

### 6. Affected Modules
- {module_name}

### 7. Implementation Reference
- Services: TODO
- Entities / Data Models: TODO

### 8. Test Requirements
- `{rule_id}-T01`: Valid happy-path test.
- `{rule_id}-T02`: Boundary / invariant violation test.

### 9. Change Policy
Changes to this rule require a formal Change Request and approval prior to merge.

### 10. Version History
- 1.0.0: Initial draft.
"""


def _update_index(index_path: Path, row: str) -> bool:
    """Append ``row`` to the RULE-INDEX catalog table and refresh the summary counters."""
    if not index_path.is_file():
        return False
    text = index_path.read_text(encoding="utf-8")
    rows = list(_INDEX_ROW.finditer(text))
    if not rows:
        return False
    if row.split("|")[1].strip() in text:
        return False
    end = rows[-1].end()
    text = text[:end] + "\n" + row + text[end:]
    total = len(_INDEX_ROW.findall(text))
    strict = len(re.findall(r"(?m)^\| \*\*BR-.*\| STRICT \|", text))
    text = re.sub(r"(\*\*Total Active Rules:\*\* )\d+", rf"\g<1>{total}", text)
    text = re.sub(r"(\*\*Protected Rules \(`STRICT`\):\*\* )\d+", rf"\g<1>{strict}", text)
    atomic_write_text(index_path, text)
    return True


def add_rule(
    project: dict[str, Any],
    modules: list[dict[str, Any]],
    *,
    module: str,
    title: str,
    description: str = "",
    constraints: list[str] | None = None,
    priority: str = "HIGH",
    category: str = "PROCESS",
    status: str = "DRAFT",
    protection: str = "CONTROLLED",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Create ``rules/<module>/BR-<DOMAIN>-NNN/{rule.yaml,rule.md}`` and register it in the index."""
    title = " ".join(title.split())
    if len(title) < 5:
        raise RouterError("--title must be at least 5 characters")
    root = Path(project["root"]).resolve()
    br_dir = root / CONFIG_NAME / "governance" / "business-rules"
    if not (br_dir / ".GOVERNANCE.md").is_file():
        raise RouterError("Business Rule Governance is not initialized. Run `ctxscribe governance init` first.")

    module_id = module.strip().casefold()
    if module_id == CORE_MODULE:
        module_name, scope = "Core", "PLATFORM"
    else:
        known = {str(m.get("id", "")).casefold(): m for m in modules}
        if module_id not in known:
            choices = ", ".join(sorted(known)) or "(none)"
            raise RouterError(f"Unknown module {module!r}. Registered modules: {choices}, or `core`.")
        module_name, scope = str(known[module_id].get("name") or module_id), "MODULE"

    rules_dir = br_dir / "rules"
    code = domain_code(module_id)
    rule_id = next_rule_id(rules_dir, code)
    rule_dir = rules_dir / module_id / rule_id
    if rule_dir.exists():
        raise RouterError(f"Rule directory already exists: {rule_dir}")

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    cons = [" ".join(c.split()) for c in (constraints or []) if c.strip()]
    yaml_text = build_rule_yaml(
        rule_id=rule_id, title=title, domain=module_name, module_name=module_name, scope=scope,
        category=category, priority=priority, status=status, protection=protection,
        description=description, constraints=cons, today=today,
    )
    md_text = build_rule_md(
        rule_id=rule_id, title=title, module_name=module_name, description=description, constraints=cons,
    )
    rel_md = f"rules/{module_id}/{rule_id}/rule.md"
    row = (
        f"| **{rule_id}** | {title.replace('|', '/')} | {module_name} | {category} | {priority} | "
        f"{protection} | `{status}` | [`rule.md`]({rel_md}) |"
    )

    files = [rule_dir / "rule.yaml", rule_dir / "rule.md"]
    index_updated = False
    if not dry_run:
        atomic_write_text(files[0], yaml_text)
        atomic_write_text(files[1], md_text)
        index_updated = _update_index(br_dir / "RULE-INDEX.md", row)

    return {
        "project_id": project["id"],
        "dry_run": dry_run,
        "rule_id": rule_id,
        "module": module_id,
        "status": status,
        "files": [p.relative_to(root).as_posix() for p in files],
        "index_updated": index_updated,
        "next_steps": [
            f"Fill the TODO sections in {rel_md} and rule.yaml",
            "Run `ctxscribe governance validate`",
            "Set status to ACTIVE through the change-request workflow once approved",
        ],
    }
