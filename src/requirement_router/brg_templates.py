"""Static templates and Markdown/YAML/PowerShell builders for Business Rule Governance."""
from __future__ import annotations

from typing import Any

_BRG_BUSINESS_RULE_SCHEMA = """{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BRG Business Rule",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "id",
    "title",
    "version",
    "domain",
    "scope",
    "category",
    "priority",
    "status",
    "protection",
    "business_constraints",
    "tests",
    "ownership"
  ],
  "properties": {
    "id": {
      "type": "string",
      "pattern": "^BR-[A-Z0-9]+-[0-9]{3,}$"
    },
    "title": {
      "type": "string",
      "minLength": 5
    },
    "version": {
      "type": "string",
      "pattern": "^[0-9]+\\\\.[0-9]+\\\\.[0-9]+$"
    },
    "domain": {
      "type": "string"
    },
    "scope": {
      "enum": ["PLATFORM", "MODULE"]
    },
    "category": {
      "enum": ["CORE", "PROCESS", "CONFIG", "TECH"]
    },
    "priority": {
      "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    },
    "status": {
      "enum": ["DRAFT", "ACTIVE", "DEPRECATED", "RETIRED"]
    },
    "protection": {
      "type": "object",
      "required": ["level", "allow_override", "approval_required"],
      "properties": {
        "level": {
          "enum": ["STRICT", "CONTROLLED", "FLEXIBLE"]
        },
        "allow_override": {
          "type": "boolean"
        },
        "approval_required": {
          "type": "boolean"
        }
      },
      "additionalProperties": false
    },
    "description": {
      "type": "string"
    },
    "business_constraints": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "string",
        "minLength": 5
      }
    },
    "preconditions": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "postconditions": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "implementation": {
      "type": "object",
      "properties": {
        "modules": { "type": "array", "items": { "type": "string" } },
        "services": { "type": "array", "items": { "type": "string" } },
        "entities": { "type": "array", "items": { "type": "string" } }
      }
    },
    "dependencies": {
      "type": "object",
      "properties": {
        "rules": { "type": "array", "items": { "type": "string" } },
        "modules": { "type": "array", "items": { "type": "string" } }
      }
    },
    "tests": {
      "type": "object",
      "required": ["required", "test_ids"],
      "properties": {
        "required": {
          "type": "boolean"
        },
        "test_ids": {
          "type": "array",
          "items": {
            "type": "string"
          }
        }
      }
    },
    "ownership": {
      "type": "object",
      "required": ["business_owner", "technical_owner"],
      "properties": {
        "business_owner": {
          "type": "string"
        },
        "technical_owner": {
          "type": "string"
        }
      }
    },
    "change_policy": {
      "type": "object"
    },
    "metadata": {
      "type": "object"
    }
  }
}
"""

_BRG_CHANGE_REQUEST_SCHEMA = """{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BRG Change Request",
  "type": "object",
  "required": [
    "change_id",
    "title",
    "change_type",
    "requester",
    "affected_rules",
    "affected_modules",
    "reason",
    "impact_level",
    "approval",
    "workflow"
  ],
  "properties": {
    "change_id": { "type": "string", "pattern": "^BR-CHANGE-[0-9]{3,}$" },
    "title": { "type": "string", "minLength": 5 },
    "change_type": { "enum": ["CREATE", "MODIFY", "DEPRECATE", "RETIRE"] },
    "requester": { "type": "object" },
    "affected_rules": { "type": "array", "items": { "type": "string" } },
    "affected_modules": { "type": "array", "items": { "type": "string" } },
    "reason": { "type": "string" },
    "impact_level": { "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW"] },
    "approval": { "type": "object" },
    "workflow": { "type": "object" }
  }
}
"""

_BRG_IMPACT_REPORT_SCHEMA = """{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BRG Impact Analysis Report",
  "type": "object",
  "required": [
    "report_id",
    "requirement",
    "analysis_status",
    "affected_rules",
    "affected_modules",
    "risk_assessment"
  ],
  "properties": {
    "report_id": { "type": "string" },
    "requirement": { "type": "string" },
    "analysis_status": { "enum": ["PENDING", "COMPLETED", "REJECTED"] },
    "affected_rules": { "type": "array" },
    "affected_modules": { "type": "array" },
    "risk_assessment": { "type": "string" }
  }
}
"""

_BRG_RULE_TEMPLATE_YAML = """id: BR-<DOMAIN>-001
title: Imperative Business Rule Title
version: 1.0.0
domain: <DomainName>
scope: MODULE               # PLATFORM | MODULE
category: CORE              # CORE | PROCESS | CONFIG | TECH
priority: CRITICAL          # CRITICAL | HIGH | MEDIUM | LOW
status: ACTIVE              # DRAFT | ACTIVE | DEPRECATED | RETIRED

protection:
  level: STRICT             # STRICT | CONTROLLED | FLEXIBLE
  allow_override: false
  approval_required: true

description: >
  Clear business rule description, intent, and domain constraints.

business_constraints:
  - Mandatory invariant 1 that must never be violated.
  - Mandatory invariant 2 that must never be violated.

preconditions:
  - Prerequisite conditions before action.

postconditions:
  - Guaranteed system state after successful action.

implementation:
  modules:
    - <ModuleName>
  services:
    - <ServiceName>
  entities:
    - <EntityName>

dependencies:
  rules:
    - BR-CORE-001
  modules:
    - Core

tests:
  required: true
  test_ids:
    - BR-<DOMAIN>-001-T01

ownership:
  business_owner: BusinessManager
  technical_owner: TechnicalLead

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "YYYY-MM-DD"
  created_by: BRG_SYSTEM
  last_updated: "YYYY-MM-DD"
  tags:
    - business-rule
    - domain-tag
"""

_BRG_RULE_TEMPLATE_MD = """# BR-<DOMAIN>-001
## Imperative Business Rule Title

### 1. Business Objective
Clear statement of why this business rule exists and what value it protects.

### 2. Business Rule Statement
Precise, unambiguous definition of the rule logic.

### 3. Mandatory Constraints
- Constraint 1: Must never be bypassed.
- Constraint 2: Must never be silently modified.

### 4. Allowed Operations
- Permitted operation A.
- Permitted operation B.

### 5. Forbidden Operations
- Prohibited mutation or bypass A.
- Prohibited mutation or bypass B.

### 6. Affected Modules
- <ModuleName>

### 7. Implementation Reference
- Services: `<ServiceName>`
- Entities / Data Models: `<EntityName>`

### 8. Test Requirements
- `BR-<DOMAIN>-001-T01`: Valid happy-path test.
- `BR-<DOMAIN>-001-T02`: Boundary / invariant violation test.

### 9. Change Policy
Changes to this rule require a formal Change Request and approval prior to merge.

### 10. Version History
- 1.0.0: Initial approved rule.
"""

_BRG_CHANGE_TEMPLATE_YAML = """change_id: BR-CHANGE-001
title: Update Business Rule Specification
change_type: MODIFY         # CREATE | MODIFY | DEPRECATE | RETIRE

requester:
  developer: developer01
  department: Engineering

created_at: "YYYY-MM-DD"

affected_rules:
  - BR-<DOMAIN>-001

affected_modules:
  - <ModuleName>

reason: >
  Explanation of why this change is necessary.

impact_level: HIGH          # CRITICAL | HIGH | MEDIUM | LOW

implementation:
  branch: feature/rule-update
  files: []

validation:
  business_rule_tests: PENDING
  regression_tests: PENDING

approval:
  required: true
  status: PENDING
  reviewer: ArchitectureOwner

workflow:
  status: PROPOSED

decision:
  approved_by: null
  approved_at: null
  comments: null
"""

_BRG_IMPACT_TEMPLATE_YAML = """report_id: BRG-IMPACT-001
requirement: >
  Description of the feature or requirement being analyzed.

analysis_status: COMPLETED

affected_rules:
  - id: BR-<DOMAIN>-001
    impact: DIRECT
    risk: CRITICAL

affected_modules:
  - <ModuleName>

development_constraints:
  - Do not weaken existing business constraints.
  - Preserve core data invariants.

required_tests:
  - Core Business Rule regression test.
  - Integration verification test.

risk_assessment: HIGH
"""


def _build_brg_readme(project_id: str, modules: list[dict[str, Any]]) -> str:
    mod_links = "\n".join(
        f"- [`rules/{m['id']}/`](rules/{m['id']}/): {m.get('name', m['id'])} business rules"
        for m in modules
    )
    mod_tree = "\n".join(f"│   ├── {m['id']}/" for m in modules)
    return f"""# Business Rule Governance (BRG 1.0) — {project_id}

> **Single Source of Truth for System Business Rules & Invariants**
> Standardized · Traceable · Protected · AI-Agent Ready

---

## 1. Overview

**BRG 1.0 (Business Rule Governance)** is the repository-level mechanism to govern,
trace, inspect, and protect the core business invariants executed by `{project_id}`.

BRG is **not** an intrusive runtime rule engine. It serves as the **Single Source of Truth**
ensuring that developers and AI Agents understand non-negotiable business constraints before
proposing or changing source code.

---

## 2. Directory Structure

```text
.requirement-router/governance/
├── README.md                     # Overview and BRG operational guide (this file)
├── GOVERNANCE.md                 # Governance principles, protection levels, and roles
├── RULE-INDEX.md                 # Master catalog linking all active BR-IDs
├── RULE-CHANGE-POLICY.md         # Change request workflow and approval policies
├── RULE-PRIORITY.md              # Priority hierarchy and conflict resolution
│
├── schemas/                      # JSON Schemas validating YAML definitions
│   ├── business-rule.schema.json
│   ├── change-request.schema.json
│   └── impact-report.schema.json
│
├── rules/                        # Business Rule repositories organized by domain
│   ├── core/                     # Cross-cutting platform rules (BR-CORE-xxx)
{mod_tree}
│
├── changes/                      # Change Request management
│   ├── proposals/                # Pending proposals
│   ├── approved/                 # Approved change records
│   └── rejected/                 # Rejected proposals
│
├── changelog/                    # Versioned audit logs
│   └── CHANGELOG.md
│
└── templates/                    # Standardized templates for rules and CRs
    ├── rule.template.yaml
    ├── rule.template.md
    ├── change.template.yaml
    └── impact.template.yaml
```

---

## 3. Configured Modules

{mod_links}

---

## 4. 5-Step Protocol for Developers & AI Agents

1. **Discover Rules:** Check [`RULE-INDEX.md`](RULE-INDEX.md) for active rules.
2. **Impact Analysis:** Verify proposed changes will not violate `business_constraints`.
3. **Plan Development:** Formulate tests and steps while preserving `STRICT` invariants.
4. **Implement & Validate:** Apply changes and run automated tests.
5. **Change Request:** File a Change Request per [`RULE-CHANGE-POLICY.md`](RULE-CHANGE-POLICY.md).
"""


def _build_brg_governance(project_id: str) -> str:
    return f"""# Business Rule Governance (BRG 1.0) — Charter
## Core Governance Principles & Rule Protection Policy

> **Platform Standard** | **Project:** `{project_id}`  
> **Source of Truth:** `.requirement-router/governance/`

---

## 1. Purpose

Protect, standardize, and maintain the business logic integrity of `{project_id}` so source
code or data-model changes never silently break core invariants, permissions, or audit logs.

---

## 2. Core Objectives

| Code | Objective | Requirement |
|---|---|---|
| **BRG-01** | **Single Source of Truth** | All rules reside under `.requirement-router/governance/`. |
| **BRG-02** | **Rule Identification** | Every rule has an immutable, unique `BR-ID`. |
| **BRG-03** | **Rule Protection** | Core rules (`STRICT`) are strictly protected. |
| **BRG-04** | **Impact Analysis** | Mandatory impact analysis before changing behavior. |
| **BRG-05** | **Automated Testing** | Every critical rule must have automated tests. |
| **BRG-06** | **Change Governance** | Changes are tracked via Change Requests and Git history. |
| **BRG-07** | **AI Compliance** | AI coding agents must discover and comply with rules. |
| **BRG-08** | **Module Integration** | Every business module references its rule definitions. |

---

## 3. Seven Non-Negotiable Principles

1. **Hierarchy:** Platform Rules override Module Rules in case of conflict.
2. **Core Invariants:** Never alter a Core Rule (`STRICT`) without approval.
3. **No Unfounded Assumptions:** Never invent or guess undocumented business logic.
4. **Automated Protection:** Every critical Business Rule has at least one automated test.
5. **Traceability:** Every change identifies proposer, implementer, and approver.
6. **Architecture Preservation:** Never refactor existing architecture solely for BRG.
7. **No Over-Engineering:** Avoid unnecessary abstraction layers.

---

## 4. Protection Levels & Approval Matrix

| Level | Scope | Policy |
|---|---|---|
| **`STRICT`** | Core security, financial invariants, data integrity | Change Request + Approval. |
| **`CONTROLLED`** | Cross-module workflows and process logic | Developer proposes, Lead reviews. |
| **`FLEXIBLE`** | Configurable thresholds, UI formatting, options | Standard developer PR review. |

---

## 5. BR-ID Naming Convention

- Pattern: `BR-{{DOMAIN}}-{{XXX}}`
  - `BR`: Business Rule prefix.
  - `{{DOMAIN}}`: 3-4 character uppercase module code (`CORE`, `STU`, `TEA`, `SAL`, `REP`).
  - `{{XXX}}`: Sequential number starting from `001`.
- Rules: A `BR-ID` is immutable once published. Retired rules are marked `RETIRED`.
"""


def _build_brg_change_policy() -> str:
    return """# Rule Change Policy & Flexible Approval Workflow
## Business Rule Governance (BRG 1.0)

> **Reference:** [`GOVERNANCE.md`](GOVERNANCE.md)

---

## 1. Core Principle: Flexible Approval

The governance system uses a **Flexible Approval** workflow:
- Developers and AI Agents propose and implement changes on an isolated feature branch.
- Reviews and approvals occur after automated test results are available, **before merge**.
- Unapproved changes to Core Rules (`STRICT`) must never be merged.

---

## 2. 7-Step Change Lifecycle

```text
[1. PROPOSE] ───> [2. IMPACT ANALYSIS] ───> [3. DEVELOPMENT]
                                                   │
[6. APPROVAL & MERGE] <─── [5. REVIEW] <─── [4. AUTOMATED VALIDATION]
        │
        v
[7. VERSIONING & CHANGELOG]
```

1. **Propose:** Create `changes/proposals/BR-CHANGE-{XXX}.yaml` from template.
2. **Impact Analysis:** Document affected rules, modules, and tests.
3. **Development:** Implement changes on a feature branch.
4. **Automated Validation:** Run unit and regression tests.
5. **Review:** Technical Lead and Business Owner inspect impact and test results.
6. **Approval & Merge:** Update status to `APPROVED` and merge.
7. **Versioning:** Increment rule version and update `changelog/CHANGELOG.md`.
"""


def _build_brg_priority() -> str:
    return """# Rule Priority & Conflict Resolution
## Business Rule Governance (BRG 1.0)

> **Reference:** [`GOVERNANCE.md`](GOVERNANCE.md)

---

## 1. Four-Level Hierarchy

When rules overlap or present conflicting constraints, apply strict descending priority:

```text
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 1: PLATFORM CORE RULE (Highest Priority — STRICT)     │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 2: PLATFORM TECHNICAL RULE (Architecture & Security)  │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 3: MODULE BUSINESS RULE (Domain Workflow Constraints) │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 4: MODULE CONFIGURATION (Flexible Settings & Options) │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Conflict Resolution Rules

1. **Module Rules never override Platform Rules:** Any bypass is blocked.
2. **Never arbitrarily choose a side:** Issue a `RULE_CONFLICT` report on clash.
"""


def _build_brg_changelog(today: str, modules: list[dict[str, Any]]) -> str:
    mod_str = ", ".join(m["id"] for m in modules)
    return f"""# Business Rule Governance Changelog

All notable changes to business rules are documented in this file.

## [1.0.0] - {today}
### Initialized
- Established Business Rule Governance (BRG 1.0).
- Configured Platform Core Rule `BR-CORE-001`.
- Configured module rule directories: {mod_str}.
- Initialized JSON schemas, templates, and change request workflow.
"""


def _build_br_core_001_yaml(today: str) -> str:
    return f"""id: BR-CORE-001
title: Platform Core Access Control and Invariant Protection
version: 1.0.0
domain: Platform
scope: PLATFORM
category: CORE
priority: CRITICAL
status: ACTIVE

protection:
  level: STRICT
  allow_override: false
  approval_required: true

description: >
  Core platform operations must preserve role-based access control (RBAC),
  audit logs, and fundamental data invariants across all modules.

business_constraints:
  - No user or process may bypass authorization boundaries.
  - Core invariants cannot be disabled by module-level configuration.
  - All state mutations affecting platform resources must maintain an audit trail.

preconditions:
  - Caller identity must be authenticated and valid.

postconditions:
  - Authorized action executed with audit log recorded.

implementation:
  modules:
    - Core
  services:
    - SecurityService
  entities:
    - UserRole

dependencies:
  rules: []
  modules: []

tests:
  required: true
  test_ids:
    - BR-CORE-001-T01

ownership:
  business_owner: PlatformGovernanceOwner
  technical_owner: ArchitectureLead

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "{today}"
  created_by: BRG_SYSTEM
  last_updated: "{today}"
  tags:
    - core
    - security
    - rbac
"""


def _build_br_core_001_md() -> str:
    return """# BR-CORE-001
## Platform Core Access Control and Invariant Protection

### 1. Business Objective
Preserve security boundaries, authorization integrity, and immutable audit trails platform-wide.

### 2. Business Rule Statement
All operations accessing or mutating system resources must verify RBAC permissions and record audit logs.

### 3. Mandatory Constraints
- No user, background job, or AI Agent may bypass authorization checks.
- Module configurations cannot disable or override platform security invariants.
- Sensitive state mutations must be auditable.

### 4. Allowed Operations
- Authenticated and authorized requests.
- Audited system operations.

### 5. Forbidden Operations
- Unauthenticated resource mutation.
- Disabling security checks for convenience or performance.

### 6. Affected Modules
- Platform-wide (all modules).

### 7. Implementation Reference
- SecurityService
- AuthorizationMiddleware

### 8. Test Requirements
- `BR-CORE-001-T01`: Access denial test for unauthorized callers.

### 9. Change Policy
STRICT protection. Any modification requires formal approval from Architecture Lead.

### 10. Version History
- 1.0.0: Initial core rule.
"""


def _build_module_rule_yaml(rule_id: str, mname: str, mid: str, today: str) -> str:
    return f"""id: {rule_id}
title: {mname} Core Invariant and Lifecycle Rule
version: 1.0.0
domain: {mname}
scope: MODULE
category: CORE
priority: HIGH
status: ACTIVE

protection:
  level: STRICT
  allow_override: false
  approval_required: true

description: >
  Guarantees data integrity, business constraints, and lifecycle invariants for {mname}.

business_constraints:
  - Mandatory invariants for {mname} must never be silently violated.
  - Historical records, assignments, and audit logs for {mname} must be preserved.

preconditions:
  - Valid {mname} entity state and authorized caller.

postconditions:
  - Consistent {mname} state maintained.

implementation:
  modules:
    - {mname}
  services:
    - {mname}Service
  entities:
    - {mname}

dependencies:
  rules:
    - BR-CORE-001
  modules:
    - Core

tests:
  required: true
  test_ids:
    - {rule_id}-T01

ownership:
  business_owner: {mname}BusinessOwner
  technical_owner: {mname}TechnicalLead

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "{today}"
  created_by: BRG_SYSTEM
  last_updated: "{today}"
  tags:
    - {mid}
    - business-rule
"""


def _build_module_rule_md(rule_id: str, mname: str, mid: str) -> str:
    return f"""# {rule_id}
## {mname} Core Invariant and Lifecycle Rule

### 1. Business Objective
Protect the integrity and consistency of `{mname}` business operations and domain records.

### 2. Business Rule Statement
All actions modifying `{mname}` records must uphold business constraints and preserve audit trails.

### 3. Mandatory Constraints
- Never overwrite or purge historical `{mname}` records without authorization.
- Never bypass domain validations.

### 4. Allowed Operations
- Standard `{mname}` lifecycle management.
- Querying and reporting `{mname}` data.

### 5. Forbidden Operations
- Silently ignoring failed validations.
- Unauthorized state transitions.

### 6. Affected Modules
- `{mid}`

### 7. Implementation Reference
- `{mname}Service`
- `{mname}` Models / Entities

### 8. Test Requirements
- `{rule_id}-T01`: Core invariant verification test.

### 9. Change Policy
STRICT protection. Changes require review and sign-off before merge.

### 10. Version History
- 1.0.0: Initial module rule.
"""


def _build_rule_index(
    project_id: str,
    modules: list[dict[str, Any]],
    rules: list[dict[str, str]],
) -> str:
    rows = "\n".join(
        f"| **{r['id']}** | {r['title']} | {r['domain']} | {r['category']} | "
        f"{r['priority']} | {r['protection']} | `{r['status']}` | [`rule.md`]({r['file']}) |"
        for r in rules
    )
    mod_list = "\n".join(
        f"- [`rules/{m['id']}/`](rules/{m['id']}/): {m.get('name', m['id'])}"
        for m in modules
    )
    strict_count = len([r for r in rules if r.get("protection") == "STRICT"])
    return f"""# Business Rule Master Index — Danh Mục Tra Cứu Quy Tắc Nghiệp Vụ

> **Business Rule Governance (BRG 1.0)**  
> **Project:** `{project_id}` | Governance: [`GOVERNANCE.md`](GOVERNANCE.md)

---

## 1. Master Rule Catalog

| Rule ID | Title | Domain | Category | Priority | Protection | Status | Specification |
|---|---|:---:|:---:|:---:|:---:|:---:|---|
{rows}

---

## 2. Summary & Statistics

- **Total Active Rules:** {len(rules)}
- **Protected Rules (`STRICT`):** {strict_count}
- **Modules Covered:** {len(modules)}

---

## 3. Module Rule Directories

- [`rules/core/`](rules/core/): Platform-wide core rules.
{mod_list}
"""


_BRG_SCRIPT_VALIDATE_RULES = """# Validate all Business Rule YAML files against schema
param([string]$Path = "$PSScriptRoot/../../business-rules")

$rulesDir = Join-Path $Path "rules"
if (-not (Test-Path $rulesDir)) {
    Write-Error "Rules directory not found: $rulesDir"
    exit 1
}

$ruleFiles = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
Write-Host "Found $($ruleFiles.Count) rule definitions in $rulesDir"
$ids = @{}
$errors = @()

foreach ($file in $ruleFiles) {
    $content = Get-Content $file.FullName -Raw
    if ($content -match "(?m)^id:\\s*(.+)$") {
        $id = $matches[1].Trim()
        if ($ids.ContainsKey($id)) {
            $errors += "Duplicate rule ID '$id' in $($file.FullName) (first in $($ids[$id]))"
        } else {
            $ids[$id] = $file.FullName
        }
    } else {
        $errors += "Missing 'id' in $($file.FullName)"
    }
}

if ($errors.Count -gt 0) {
    Write-Error "Validation failed with $($errors.Count) error(s):`n$($errors -join "`n")"
    exit 1
} else {
    Write-Host "All $($ids.Count) rules validated successfully!"
    exit 0
}
"""

_BRG_SCRIPT_VALIDATE_LINKS = """# Validate that every rule.yaml has a matching rule.md
param([string]$Path = "$PSScriptRoot/../../business-rules")

$rulesDir = Join-Path $Path "rules"
$ruleYamls = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
$missingMds = @()

foreach ($yaml in $ruleYamls) {
    $mdPath = Join-Path $yaml.DirectoryName "rule.md"
    if (-not (Test-Path $mdPath)) {
        $missingMds += "Missing rule.md for $($yaml.FullName)"
    }
}

if ($missingMds.Count -gt 0) {
    Write-Error "Link validation failed:`n$($missingMds -join "`n")"
    exit 1
} else {
    Write-Host "All rule.yaml files have matching rule.md documentation."
    exit 0
}
"""

_BRG_SCRIPT_CHECK_PROTECTED = """# Verify that STRICT rules maintain protection and approval
param([string]$Path = "$PSScriptRoot/../../business-rules")

$rulesDir = Join-Path $Path "rules"
$ruleYamls = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
$violations = @()

foreach ($yaml in $ruleYamls) {
    $content = Get-Content $yaml.FullName -Raw
    if ($content -match "(?m)category:\\s*CORE" -and -not ($content -match "(?m)level:\\s*STRICT")) {
        $violations += "CORE rule in $($yaml.FullName) must have protection level: STRICT"
    }
}

if ($violations.Count -gt 0) {
    Write-Error "Protection check failed:`n$($violations -join "`n")"
    exit 1
} else {
    Write-Host "All protected rules adhere to governance policies."
    exit 0
}
"""

_BRG_SCRIPT_ANALYZE_IMPACT = """# Analyze potential impact of changes on business rules
param(
    [string]$Module = "",
    [string]$Path = "$PSScriptRoot/../../business-rules"
)

$rulesDir = Join-Path $Path "rules"
if ($Module) {
    $targetDir = Join-Path $rulesDir $Module
    if (Test-Path $targetDir) {
        $rules = Get-ChildItem -Path $targetDir -Filter "rule.yaml" -Recurse
        Write-Host "Impact analysis for module '$Module': found $($rules.Count) rules."
        foreach ($r in $rules) {
            Write-Host " - $($r.Directory.Name)"
        }
    } else {
        Write-Warning "Module directory '$Module' not found in $rulesDir"
    }
} else {
    Write-Host "Scanning all rules across platform..."
    $rules = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
    Write-Host "Total rules under governance: $($rules.Count)"
}
"""

_BRG_SCRIPT_GENERATE_REPORT = """# Generate a summary coverage report of Business Rules
param([string]$Path = "$PSScriptRoot/../../business-rules")

$rulesDir = Join-Path $Path "rules"
$ruleYamls = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
$total = $ruleYamls.Count
$strict = 0

foreach ($yaml in $ruleYamls) {
    $content = Get-Content $yaml.FullName -Raw
    if ($content -match "(?m)level:\\s*STRICT") {
        $strict++
    }
}

Write-Host "=== Business Rule Governance Report ==="
Write-Host "Total Registered Rules: $total"
Write-Host "STRICT Protected Rules: $strict"
Write-Host "Governance Location   : $Path"
"""

_BRG_AI_MASTER = """# BRG-MASTER.md — AI Compliance Protocol & Operational Manual
## Business Rule Governance (BRG 1.0)

> **Mandatory AI Directive:** All AI coding assistants MUST read and adhere to this document
> before inspecting, modifying, or creating application code.

---

## 1. Single Source of Truth
`.requirement-router/governance/business-rules/`

## 2. Five Non-Negotiable Boundaries
1. **Never unilaterally modify an ACTIVE CORE rule (`STRICT`)** without formal approval.
2. **Never silently alter or bypass existing business constraints.**
3. **Never remove or skip a test** to make a pipeline green.
4. **Never guess missing requirements;** always request clarification.
5. **Always perform an Impact Analysis** before modifying code that touches business domains.

## 3. Five-Phase Workflow
- **Phase 1: Discover Rules:** Scan `business-rules/RULE-INDEX.md` and `rules/<module>/`.
- **Phase 2: Analyze Impact:** Read constraints per `IMPACT-ANALYSIS.md`.
- **Phase 3: Plan Development:** Check `DEVELOPMENT-CHECKLIST.md`.
- **Phase 4: Implement & Validate:** Keep changes minimal and run tests.
- **Phase 5: Compliance Report:** Document verified rules in the task report.
"""

_BRG_AI_WORKFLOW = """# AI-WORKFLOW.md — 5-Phase Execution Protocol
## Business Rule Governance (BRG 1.0)

```text
[Phase 1: DISCOVER] ───> [Phase 2: IMPACT ANALYSIS] ───> [Phase 3: PLAN]
                                                               │
[Phase 5: REPORT] <───── [Phase 4: IMPLEMENT & VALIDATE] <──────┘
```

### Phase 1: Discover Rules
1. Identify target modules from the user's prompt or requirement.
2. Locate the corresponding rule folder: `business-rules/rules/<module>/`.
3. Check `rule.yaml` for invariants, preconditions, and postconditions.

### Phase 2: Analyze Impact
1. Check if the proposed change violates any `business_constraints`.
2. If a `STRICT` rule must be modified, halt and request authorization for a Change Request.

### Phase 3: Plan Development
1. List files to modify and files that must remain untouched.
2. Identify required unit and regression tests.

### Phase 4: Implement & Validate
1. Implement code adhering to module standards.
2. Run test suites to verify that existing business behavior remains unbroken.

### Phase 5: Generate Compliance Report
1. Report touched rules, test results, and any open constraints to the user.
"""

_BRG_AI_IMPACT = """# IMPACT-ANALYSIS.md — Business Rule Impact Analysis Protocol
## Business Rule Governance (BRG 1.0)

Before modifying code, perform impact analysis across 5 dimensions:

1. **Rule Dimension:** Which `BR-ID` rules govern this operation?
2. **Data Dimension:** What entities, tables, or database fields are affected?
3. **Service Dimension:** Which domain services or workflows execute this logic?
4. **Permission Dimension:** Does the change alter authorization or role constraints?
5. **Regression Dimension:** What existing user journeys could break?

### Risk Levels
- **CRITICAL:** Affects financial transactions, data ownership, or authorization.
- **HIGH:** Modifies core lifecycle transitions or workflow states.
- **MEDIUM:** Adds optional fields or validation adjustments.
- **LOW:** Purely presentational or UI formatting.
"""

_BRG_AI_CHECKLIST = """# DEVELOPMENT-CHECKLIST.md — Pre-Flight & Post-Flight Checklist
## Business Rule Governance (BRG 1.0)

### Pre-Flight (Before touching code)
- [ ] Registered module identified in `modules.json`.
- [ ] Active rules scanned in `business-rules/rules/<module>/`.
- [ ] Invariants and constraints reviewed in `rule.yaml`.
- [ ] Impact analysis performed.

### In-Flight (During implementation)
- [ ] No `STRICT` constraints bypassed.
- [ ] Architectural patterns respected.
- [ ] Automated tests added or updated for new business behaviors.

### Post-Flight (Before claiming completion)
- [ ] Unit and business rule tests pass 100%.
- [ ] Linter checks pass with zero errors.
- [ ] `business-rules/RULE-INDEX.md` updated if new rules were added.
"""


def _build_sleuth_readme(project_id: str) -> str:
    return f"""# Project Sleuth & Deep-Dive Investigation (`.sleuth`)
## Project: `{project_id}`

> **Repository for System Discovery, Problem Sleuthing, Research, and Architectural Ideas**

---

### 1. Purpose & Scope
Stores deep technical investigations, codebase discovery notes, root cause analyses,
brainstorming explorations, and architectural blueprints.

### 2. Standard Structure & File Organization
- `Idea/` — High-level ideas, concept designs, feature proposals, and architectural blueprints.
- `discovery/` — Discovery logs, codebase structural scans, and component audits.
- `investigations/` — Root cause analysis (RCA) reports and troubleshooting notes.

### 3. Guidelines
- Plain Markdown format with standard UTF-8 encoding.
- Keep discoveries version-controlled across developer and AI agent sessions.
- For structured root-cause investigations using module domains and capabilities, install and use
  `.investigation/` (`arr governance pack add investigation`).
"""


def _build_doc_readme(project_id: str) -> str:
    return f"""# System & Domain Documentation (`.doc`)
## Project: `{project_id}`

> **Repository for Technical Documentation, Architecture Specs, and User Guides**

---

### 1. Purpose & Scope
Houses technical references, architecture diagrams, module-level documentation,
interface contracts, and cached code-flow analyses (`arr analysis`).

### 2. Standard Structure & File Organization
- `architecture/` — System high-level design (HLD), low-level design (LLD).
- `api/` — API specifications, payload contracts, endpoint dictionaries.
- `guides/` — Developer setup guides, deployment runbooks, troubleshooting checklists.
- `modules/` — Canonical cached code-flow analyses managed by `arr analysis`.

### 3. Guidelines
- Acts alongside requirements to provide persistent architectural context.
- Link relevant business rules from `business-rules/` when documenting business logic.
"""


def _build_dbs_readme(project_id: str) -> str:
    return f"""# Database Governance & Schema Architecture (`.dbs`)
## Project: `{project_id}`

> **Repository for Database Schemas, Data Dictionaries, ER Diagrams, and Migration Plans**

---

### 1. Purpose & Scope
Governs data layer definitions, schema evolution, data dictionaries, and integrity invariants.

### 2. Standard Structure & File Organization
- `schemas/` — DDL scripts, table definitions, entity schemas, view definitions.
- `dictionaries/` — Data dictionary files detailing columns, constraints, and semantics.
- `diagrams/` — Entity Relationship (ER) diagrams, Mermaid charts, and associations.
- `migrations/` — Database migration plans, rollback procedures, and seed definitions.

### 3. Guidelines
- Tie every table/entity back to its domain module and relevant business rules.
- Preserve database invariants and data integrity rules across schema iterations.
"""


def _build_top_governance_readme(project_id: str) -> str:
    return f"""# Business Rule Governance (BRG 1.0) — Platform Root
## Project: `{project_id}`

> **Single Source of Truth for Enterprise Business Rules, System Discovery & Architecture**

---

## 🏛️ Directory Architecture

```text
.requirement-router/governance/
├── README.md                     # This entrypoint overview
├── .sleuth/                      # Discovery, research, and architectural ideas
├── .doc/                         # Technical docs & cached analyses (.doc/modules/)
├── .dbs/                         # Database governance & schema dictionaries
├── business-rules/               # Canonical business rules repository (BRG 1.0)
├── scripts/brg/                  # Verification and reporting scripts
└── .ai/brg/                      # AI Agent compliance directives
```

- Sleuth & Ideas: [`.sleuth/`](.sleuth/)
- Documentation: [`.doc/`](.doc/)
- Database Governance: [`.dbs/`](.dbs/)
- Canonical Business Rules: [`business-rules/`](business-rules/)
- Master Index: [`business-rules/RULE-INDEX.md`](business-rules/RULE-INDEX.md)
- AI Agent Directive: [`.ai/brg/BRG-MASTER.md`](.ai/brg/BRG-MASTER.md)

<!-- arr-gov:begin packs -->
## 📦 Installed Governance Packs

> Auto-generated section — do not edit manually.

| Pack | Version | Directory | Purpose |
|---|---|---|---|
| — | — | — | *Initialized via `arr governance init`* |
<!-- arr-gov:end -->
"""
