# BRG 1.0 – Universal Business Rule Governance Standard

**Architecture & Implementation Specification · Version 1.0 · Tech-Agnostic & AI-Agent Ready**

> **Core Philosophy:** BRG (Business Rule Governance) is **not** a runtime Business Rule Engine that replaces your application's business logic. It is a **Git-native governance, traceability, protection, and validation layer** that safeguards the business rules your system already executes—without forcing architectural rewrites, framework migrations, or extra database tables.

---

## 1. Objectives & Architectural Principles

### 1.1. Core Objectives

| Code | Objective | Expected Outcome |
| :--- | :--- | :--- |
| **BRG-01** | **Single Source of Truth** | One canonical registry for all business rules across the repository |
| **BRG-02** | **Rule Identification** | Every rule is uniquely identified by an immutable `BR-ID` |
| **BRG-03** | **Rule Protection** | Strict safeguards prevent unauthorized modification of Core Rules |
| **BRG-04** | **Impact Analysis** | Mandatory dependency & risk analysis before changing source code |
| **BRG-05** | **Automated Testing** | Automated regression tests protect critical business invariants |
| **BRG-06** | **Change Governance** | Full audit trail of proposals, reviews, and approvals |
| **BRG-07** | **AI Compliance** | AI coding agents must discover, respect, and validate rules |
| **BRG-08** | **Scaffolding Integration** | Code generators/templates integrate BRG references automatically |

### 1.2. Seven Non-Negotiable Principles

1. **Platform Rules override Module Rules** in case of conflict.
2. **No developer may unilaterally alter a Core Rule (`STRICT`)** without formal approval.
3. **No AI Agent may invent or assume** an undocumented business rule; ambiguity must be escalated to humans.
4. **Every critical Business Rule must be backed by at least one automated test.**
5. **Every rule change must be traceable** to its proposer, implementer, and approver (with Git/PR evidence).
6. **Never refactor existing application architecture solely to accommodate BRG.**
7. **Avoid unnecessary abstraction layers** when existing services/modules already suffice.

---

## 2. Three-Layer Architecture

```mermaid
flowchart TB
    subgraph L1["1. Governance Layer (Single Source of Truth)"]
        Registry["Rule Registry (Triple-Format)<br/>rule.yaml + rule.md + rule-visual-guide.md"]
        Policy["Protection Policy<br/>STRICT / CONTROLLED / FLEXIBLE"]
        Approval["Approval Matrix<br/>Business Owner + Tech Lead"]
        CR["Change Management<br/>Change Requests & Impact Reports"]
    end

    subgraph L2["2. Integration Layer (Automation & Guardrails)"]
        AI["AI Agent Protocol<br/>5-Phase Workflow (AGENTS.md)"]
        Scripts["Validation Tooling<br/>Schema, Link, Protection & Visual Scripts"]
        CICD["CI/CD Quality Gate<br/>Automated PR Checks"]
        Scaffolding["Code Generators / Templates<br/>Optional Module Integration"]
    end

    subgraph L3["3. Target Application (Any Tech Stack)"]
        App["Existing Application Codebase<br/>(Monolith, Modular, Microservices, Vertical Slice...)"]
        DB["Existing Data Store<br/>(SQL / NoSQL, Migrations or DB-First)"]
        Tests["Automated Rule Test Suite<br/>(xUnit, Jest, Vitest, Pytest, JUnit...)"]
    end

    Registry --> Policy --> Approval --> CR
    CR --> Scripts --> CICD
    AI --> App
    CICD --> Tests --> App
    App --> DB
```

---

## 3. Canonical Package Structure (`governance/brg/`)

To keep governance portable across branches and repositories—and isolated from IDE-specific or `.gitignore`d folders—BRG is packaged under a single canonical root directory:

```text
<ProjectRoot>/
├── governance/
│   └── brg/
│       ├── VERSION                          # BRG_VERSION=1.0.0, BRG_SCHEMA_VERSION=1.0
│       ├── README.md                        # Package overview & quickstart
│       ├── GOVERNANCE.md                    # Core governance charter
│       ├── RULE-INDEX.md                    # Master catalog linking all BR-IDs
│       ├── BRG-STANDARD.md                  # This universal specification
│       │
│       ├── schemas/                         # JSON Schemas (Draft-07)
│       │   ├── business-rule.schema.json
│       │   ├── change-request.schema.json
│       │   └── impact-report.schema.json
│       │
│       ├── rules/                           # Organized by domain/module
│       │   ├── core/                        # Cross-cutting platform rules (BR-CORE-xxx)
│       │   │   └── BR-CORE-001/
│       │   │       ├── rule.yaml            # Machine-readable specification
│       │       │       ├── rule.md              # Human-readable specification
│       │       │       └── rule-visual-guide.md # Mermaid flowcharts & troubleshooting
│       │   └── <domain>/                    # Domain-specific rules (e.g., orders, billing, users)
│       │
│       ├── templates/                       # Standardized authoring templates
│       │   ├── rule.template.yaml
│       │   ├── rule.template.md
│       │   ├── change.template.yaml
│       │   └── impact.template.yaml
│       │
│       ├── changes/                         # Change Request YAML records
│       ├── changelog/                       # Versioned governance changelogs
│       │
│       ├── scripts/brg/                     # Cross-platform automation scripts
│       │   ├── validate-rules.ps1
│       │   ├── validate-links.ps1
│       │   ├── check-protected-rules.ps1
│       │   ├── analyze-impact.ps1
│       │   ├── generate-report.ps1
│       │   ├── generate-compliance-report.ps1
│       │   └── generate-visual-guides.ps1
│       │
│       ├── ai/                              # AI Agent context & checklists
│       │   ├── BRG-MASTER.md
│       │   ├── AI-WORKFLOW.md
│       │   ├── IMPACT-ANALYSIS.md
│       │   └── DEVELOPMENT-CHECKLIST.md
│       │
│       └── docs/                            # Supporting governance policies
│           ├── CHANGE-POLICY.md
│           ├── PRIORITY.md
│           └── CHANGELOG.md
│
├── AGENTS.md                                # Shared AI coding & BRG compliance instructions
└── .github/workflows/                       # Optional CI/CD validation pipeline
```

### Triple-Format Rule Standard

Every rule directory (`rules/<domain>/<BR-ID>/`) contains three synchronized artifacts:

| File | Audience | Purpose |
| :--- | :--- | :--- |
| **`rule.yaml`** | Tooling, CI/CD, AI Agents | Structured metadata, constraints, ownership, test IDs |
| **`rule.md`** | Engineers, QA, Product Owners | Narrative business objective, allowed/forbidden behaviors |
| **`rule-visual-guide.md`** | Everyone (30-second onboarding) | Mermaid flowcharts, entity mindmaps, troubleshooting matrix |

---

## 4. Business Rule YAML Specification

### 4.1. Canonical `rule.yaml` Template

```yaml
id: BR-<DOMAIN>-001
title: Concise Imperative Rule Title
version: 1.0.0
domain: <DomainName>          # e.g., Platform, Billing, Orders, Users
scope: PLATFORM               # PLATFORM | MODULE
category: CORE                # CORE | PROCESS | CONFIG | TECH
priority: CRITICAL            # CRITICAL | HIGH | MEDIUM | LOW
status: ACTIVE                # DRAFT | ACTIVE | DEPRECATED

protection:
  level: STRICT               # STRICT | CONTROLLED | FLEXIBLE
  allow_override: false
  approval_required: true

description: >
  Clear summary of the invariant or business rule enforced by the system.

business_constraints:
  - Invariant 1 that must never be violated.
  - Invariant 2 that must never be violated.

preconditions:
  - Required state or authorization before execution.

postconditions:
  - Guaranteed system state after successful execution.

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
    - BR-<DOMAIN>-001-T02

ownership:
  business_owner: <BusinessOwnerRole>
  technical_owner: <TechLeadRole>

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "YYYY-MM-DD"
  created_by: BRG_SYSTEM
  last_updated: "YYYY-MM-DD"
  tags:
    - core
    - domain-tag
```

### 4.2. Protection Levels & Approval Authority Matrix

| Protection Level | Scope | Required Approvers | Required Evidence |
| :--- | :--- | :--- | :--- |
| **`STRICT`** | Core security, financial integrity, immutable audit trails | **Business Owner + Technical Lead** | Git PR approval / signed decision log before merge |
| **`CONTROLLED`** | Operational workflows and cross-module processes | **Product/Domain Manager + Technical Lead** | Change Request YAML + Git PR review |
| **`FLEXIBLE`** | Configurable thresholds, UI formatting, non-critical options | **Technical Lead or Senior Module Engineer** | PR description & commit reference |
| **AI Agent** | *All levels* | **Zero approval authority** | May propose CRs and run checks; cannot self-approve |

---

## 5. Change Governance (Flexible Approval Workflow)

BRG balances velocity and safety:
- **New features that do not alter existing rules:** Developers implement directly with standard PR code review.
- **Changes to `CONTROLLED` / `FLEXIBLE` rules:** Developer proposes a Change Request, implements on a feature branch, runs tests, and obtains Manager/Tech Lead review before merge.
- **Changes to `STRICT` (Core) rules:** Formal Change Request + Impact Analysis + explicit Business Owner & Technical Lead approval **before merge**.

### 5.1. Change Request Lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create CR-YYYYMMDD-XXX.yaml
    DRAFT --> PROPOSED: Attach Impact Analysis
    PROPOSED --> ANALYZING: Verify affected rules & tests
    ANALYZING --> IN_DEVELOPMENT: Implement on feature branch
    IN_DEVELOPMENT --> VALIDATING: Run rule tests & BRG scripts
    VALIDATING --> PENDING_REVIEW: Open Pull Request
    PENDING_REVIEW --> REJECTED: Fails business/architecture review
    REJECTED --> [*]
    PENDING_REVIEW --> APPROVED: Signed off by required authority
    APPROVED --> MERGED: Merge into protected branch
    MERGED --> RELEASED: Rule version & changelog updated
    RELEASED --> [*]
```

---

## 6. AI Agent Governance Protocol

All AI coding assistants (Antigravity, Claude Code, Cursor, Copilot, etc.) operating in the repository must follow the **Five-Phase Execution Protocol**:

1. **DISCOVER RULES:** Scan `RULE-INDEX.md` and `governance/brg/rules/` to identify all rules affecting the target module and their protection levels.
2. **ANALYZE IMPACT:** Evaluate affected invariants, preconditions, services, entities, and dependencies per `ai/IMPACT-ANALYSIS.md`.
3. **PLAN DEVELOPMENT:** Formulate an implementation and test plan. If any `STRICT` rule is impacted, draft a Change Request and **halt for human approval** before modifying rule behavior.
4. **IMPLEMENT & VALIDATE:** Apply minimal, clean edits; add/update automated Business Rule Tests; run `validate-rules.ps1`, `validate-links.ps1`, and `check-protected-rules.ps1`.
5. **GENERATE COMPLIANCE REPORT:** Run `generate-compliance-report.ps1` and verify the project builds cleanly with zero errors.

### AI Hard Boundaries
- **Never** weaken constraints or delete/skip tests to force a green build.
- **Never** set `status: APPROVED` or self-approve a Change Request.
- **Never** guess missing business requirements—ask for clarification instead.

---

## 7. Multi-Stack Adapter Guide (Project-Agnostic Integration)

BRG's governance layer (`governance/brg/`) is completely independent of your runtime stack. Adapt **Section 3 (Tests)** and **Section 4 (CI/CD)** to match your project:

| Tech Stack | Recommended Rule Test Framework | Example Test Command | Build Verification |
| :--- | :--- | :--- | :--- |
| **.NET / C#** | xUnit + FluentAssertions + Moq | `dotnet test --filter "Category=BusinessRule"` | `dotnet build --no-restore` |
| **Node.js / TypeScript** | Vitest or Jest | `npx vitest run tests/business-rules` | `npm run build` / `tsc --noEmit` |
| **Python** | Pytest | `pytest tests/business_rules -m business_rule` | `ruff check` / `mypy` |
| **Java / Kotlin** | JUnit 5 + AssertJ + Mockito | `./gradlew test --tests "*BusinessRule*"` | `./gradlew build` |
| **Go** | Standard `testing` + `testify` | `go test ./tests/business_rules/...` | `go build ./...` |

---

## 8. Priority & Conflict Resolution

When multiple rules apply to the same operation, resolve conflicts in strict descending order:

1. **Platform Security & Integrity Rules (`BR-CORE-*`, `STRICT`)** — Highest priority.
2. **Regulatory / Financial Invariants (`CORE`, `STRICT`)**.
3. **Cross-Module Process Rules (`CONTROLLED`)**.
4. **Module-Specific Rules (`MODULE` scope)**.
5. **Configuration & Presentation Rules (`FLEXIBLE`)** — Lowest priority.

---

## 9. Business Rule Traceability Chain

Every governed change must maintain an unbroken end-to-end traceability chain:

$$\text{Business Requirement} \longrightarrow \text{BR-ID Specification} \longrightarrow \text{Code Implementation} \longrightarrow \text{Automated Rule Tests} \longrightarrow \text{PR Approval \& Changelog}$$

---

## 10. Acceptance Criteria (AC-01 to AC-12)

A project's BRG adoption is considered compliant when all 12 criteria pass:

| ID | Criterion | Verification Method |
| :--- | :--- | :--- |
| **AC-01** | Canonical `governance/brg/` directory structure exists | Directory check |
| **AC-02** | JSON Schema validates rule definitions | `business-rule.schema.json` |
| **AC-03** | Authoring templates exist for rules, CRs, and impact | `templates/` check |
| **AC-04** | Zero duplicate `BR-ID` identifiers across registry | `validate-rules.ps1` |
| **AC-05** | Core Rule protection mechanism active | `check-protected-rules.ps1` |
| **AC-06** | Change Request workflow & policy documented | `docs/CHANGE-POLICY.md` |
| **AC-07** | Impact Analysis protocol & template established | `ai/IMPACT-ANALYSIS.md` |
| **AC-08** | Automated Business Rule Tests exist for active rules | `generate-report.ps1` |
| **AC-09** | Validation & Link Integrity Gates pass | `validate-links.ps1` |
| **AC-10** | AI Agent Governance Protocol integrated | `AGENTS.md` + `ai/BRG-MASTER.md` |
| **AC-11** | Scaffolding / Generator integration (if applicable) | Template/hook verification |
| **AC-12** | Zero invasive changes to existing app architecture | Architecture & build check |

---

## 11. Adopting BRG in a New Project (5-Minute Quickstart)

1. **Copy the package:** Copy `governance/brg/` (excluding project-specific `rules/<domain>/` folders, keeping `rules/core/BR-CORE-001` as a starter) and `AGENTS.md` into the new repository.
2. **Whitelist in `.gitignore`:**
   ```gitignore
   /governance/*
   !/governance/brg/
   !/governance/brg/**
   !/AGENTS.md
   ```
3. **Adapt domain folders:** Create `rules/<your-domain>/` directories matching your application's bounded contexts (e.g., `auth`, `orders`, `payments`).
4. **Wire CI/CD:** Add `validate-rules.ps1`, `validate-links.ps1`, `check-protected-rules.ps1`, and your stack's Business Rule test command to your PR pipeline.
5. **Verify:** Run `pwsh governance/brg/scripts/brg/generate-compliance-report.ps1` and confirm **100% (12/12)** compliance.
