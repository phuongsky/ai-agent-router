# Governance Packs Architecture & Implementation Design (v2.2.0)

> **Status:** Draft for Review  
> **Date:** 2026-12-06  
> **Reference Sources:** `docs/.sleuth/Idea/GOVERNANCE-PACKS-GUIDE.md`, `docs/.sleuth/Idea/engine.py`  
> **Scope:** Phases P0–P3 (`src/requirement_router/governance/`, `_base` pack, `investigation` pack, CLI commands, context sync, wheel packaging, English templates/docs, and tests)

---

## 1. Overview & Goals

Transform the existing project governance mechanism (`arr governance init`) from static Python string templates in `core.py` into an extensible, pack-based **Governance Packs** subsystem (`src/requirement_router/governance/`).

Key objectives:
1. **Self-contained packs**: Each governance pack resides in its own dot-prefixed directory under `.requirement-router/governance/<pack-dir>/` (e.g., `.investigation/`), carrying its own `README.md`, `AGENTS.md`, `SKILL.md`, `manifest.json`, `CHANGELOG.md`, and `.arr-lock.json`.
2. **Shared common standards (`_base`)**: Universal AI behavioral contracts (`GUARDRAILS.md`, `EVIDENCE-STANDARD.md`, `CONFIDENCE-LEVELS.md`, `OUTPUT-STANDARD.md`, `PACK-CONTRACT.md`, `GLOSSARY.md`) live once in `.requirement-router/governance/.ai/common/` alongside `.requirement-router/governance/AGENTS.md` and `governance.json`.
3. **Module → Domain generalization**: Every registered business module in `.requirement-router/modules.json` (including `general`) receives a dedicated `domains/<module-id>/` profile inside installed module-aware packs. Adding a new module later only requires running `arr governance sync`.
4. **Safe, non-destructive upgrades**: Separate `seed` files (user-owned, initialized once) from `managed` files (machine-regenerated). Track SHA-256 hashes in `.arr-lock.json` so unmodified seed files can be upgraded safely while user-edited files are preserved (`skipped_modified`) unless `--force` is explicitly passed.
5. **Cross-platform validation in Python**: Replace OS-specific validation dependencies with `arr governance validate`, checking frontmatter references, domain coverage, broken local Markdown links, path safety, and file line-count thresholds.
6. **Full English localization & backward compatibility**: All templates, CLI messages, engine output, and docs pushed to Git are written in English; existing BRG (`business-rules/`, `scripts/brg/`, `.ai/brg/`) and `.sleuth/`, `.doc/`, `.dbs/` remain intact.

---

## 2. Architecture & Component Layout

### 2.1 Package Layout (`src/requirement_router/`)

```text
src/requirement_router/
├── __init__.py                        # Bump to 2.2.0
├── core.py                            # Keep existing logic; add dry_run to init_governance,
│                                      # update _build_sleuth_readme, extend _render_context_block,
│                                      # add GovernancePackNotFound
├── cli.py                             # Extend `arr governance` subcommands + dry-run/sync/validate/pack
├── agent_adapters.py                  # Add optional governance hint to adapter_status()
└── governance/
    ├── __init__.py
    ├── engine.py                      # Pack loader, planner, SHA-256 lockfile applier, manifest
    │                                  # builder, frontmatter parser, sync, and Python validator
    └── packs/
        ├── _base/                     # Automatically applied by `arr governance init`
        │   ├── pack.json
        │   └── templates/
        │       ├── AGENTS.md
        │       └── .ai/
        │           └── common/
        │               ├── GUARDRAILS.md
        │               ├── EVIDENCE-STANDARD.md
        │               ├── CONFIDENCE-LEVELS.md
        │               ├── OUTPUT-STANDARD.md
        │               ├── PACK-CONTRACT.md
        │               └── GLOSSARY.md
        └── investigation/             # Optional pack applied via `arr governance pack add investigation`
            ├── pack.json
            └── templates/
                ├── README.md
                ├── AGENTS.md
                ├── SKILL.md
                ├── CHANGELOG.md
                ├── methodology.md
                ├── workflows/
                │   ├── _template.md
                │   └── general-root-cause.md
                ├── capabilities/
                │   ├── README.md
                │   ├── explore/method.md
                │   ├── inquiry/method.md
                │   ├── sleuth/method.md
                │   ├── probe/method.md
                │   └── research/method.md
                ├── domains/
                │   ├── _relations.md
                │   └── __module__/
                │       ├── context.md
                │       ├── entities.md
                │       ├── metrics.md
                │       ├── business-rules.md
                │       ├── data-sources.md
                │       └── red-flags.md
                ├── templates/
                │   └── investigation-report.md
                ├── cases/
                │   └── README.md
                └── evals/
                    └── README.md
```

### 2.2 Target Project Layout (`.requirement-router/governance/`)

```text
.requirement-router/
├── modules.json
├── requirements/<module>/...
└── governance/
    ├── README.md                      # Existing overview + <!-- arr-gov:begin packs --> index block
    ├── AGENTS.md                      # Governance entrypoint (<= 60 lines) from _base
    ├── governance.json                # Managed registry of installed packs, versions, modules
    ├── .ai/
    │   ├── brg/                       # Existing BRG AI directives
    │   └── common/                    # Shared rules from _base (6 files)
    ├── .sleuth/                       # Manual discovery & ideas (README notes .investigation/)
    ├── .doc/                          # Technical documentation
    ├── .dbs/                          # Database governance
    ├── business-rules/                # Canonical BRG 1.0 repository
    ├── scripts/brg/                   # PowerShell scripts
    └── .investigation/                # Installed by `arr governance pack add investigation`
        ├── README.md
        ├── AGENTS.md                  # <= 60 lines; progressive file-load order
        ├── SKILL.md
        ├── manifest.json              # Managed index generated from disk frontmatter + tree
        ├── .arr-lock.json             # Managed SHA-256 checksums for non-destructive updates
        ├── CHANGELOG.md
        ├── methodology.md
        ├── workflows/
        ├── capabilities/
        ├── domains/
        │   ├── _modules.md            # Managed module table from modules.json
        │   ├── _relations.md          # Seed cross-module join map
        │   └── <module-id>/           # Generated for every module in modules.json (incl. general)
        ├── templates/
        ├── cases/                     # Only writable directory declared in pack.json
        └── evals/
```

---

## 3. Core Engine Mechanics (`governance/engine.py`)

### 3.1 `pack.json` Schema & Pack Discovery
- `list_available_packs()` scans immediate subdirectories of `PACKS_DIR` containing `pack.json`.
- Each `pack.json` declares:
  - `schema_version` (`1`), `id` (`[a-z_][a-z0-9_-]{1,31}`, allowing internal `_base`), `version`, `dir` (`"."` for `_base`, `".investigation"` for `investigation`), `description`, `mode` (`"read-only"`), `writable` (`["cases"]`), `managed` (relative POSIX paths treated as machine-regenerated).
- Attempting to load an unknown or malformed `pack_id` raises `GovernancePackNotFound` (a `RouterError` subclass mapped to CLI error code `GOVERNANCE_PACK_NOT_FOUND`).

### 3.2 Frontmatter Subset Parser (No External Dependencies)
Because the project restricts runtime dependencies to `mcp>=1.28,<2` (no PyYAML), `parse_frontmatter(text)` parses a clean, deterministic YAML subset between leading `---\n...\n---\n` fences:
- `key: value` scalars (quotes stripped)
- `key: [a, b, c]` inline lists
- `key: >` / `>-` / `|` folded multi-line scalar values (indented continuation lines joined with spaces)
- No multi-line `- item` lists or inline `#` comments inside frontmatter.

### 3.3 Planning & Lockfile Application (`plan_pack`, `apply_plan`)
1. `plan_pack(pack_id, project_id, modules)`:
   - Walks all files under `packs/<pack_id>/templates/`.
   - Files with `__module__` in their relative path are expanded once per module in `modules` (including `general`), validating that every `module["id"]` contains safe characters and stays inside the project root via `core.safe_path`.
   - Replaces `{{project_id}}`, `{{pack_id}}`, `{{pack_version}}`, `{{module_id}}`, `{{module_name}}`, and `{{module_aliases}}`.
   - For packs with module domains (`domains/__module__/`), appends a `managed` `domains/_modules.md` table.
2. `apply_plan(root, pack_dir, plan, dry_run=False, overwrite_modified=False)`:
   - Reads `.arr-lock.json` inside `<GOV_REL>/<pack_dir>/` (if present).
   - Computes target SHA-256 for each planned file (normalized with trailing newline, `\n` line endings).
   - Decision matrix per file:
     - Missing on disk → `created`
     - Matches target SHA-256 → `unchanged`
     - `kind == "managed"` OR current disk SHA-256 equals recorded lockfile SHA-256 OR `overwrite_modified=True` → `updated`
     - Otherwise (user edited a `seed` file) → `skipped_modified` (preserved untouched!)
   - When `dry_run=False`, performs atomic writes (`tmp` + `os.replace`) and updates `.arr-lock.json`.

### 3.4 Disk-Driven `manifest.json` & `governance.json`
- After `apply_plan(..., dry_run=False)`, `build_manifest(pack_root, pack)` inspects the actual files on disk (`workflows/*.md`, `capabilities/*/method.md`, `domains/*/`) so user-added workflows and domain folders are automatically indexed into `manifest.json` without manual editing.
- `governance.json` (in `.requirement-router/governance/governance.json`) tracks installed packs (`id`, `version`, `dir`, `modules`) so `arr governance sync` and `arr governance status` know which packs are active.
- `governance/README.md` maintains an installed-packs table inside `<!-- arr-gov:begin packs -->` ... `<!-- arr-gov:end -->` markers. Using `arr-gov:begin` explicitly avoids colliding with `core.sync_context` (`<!-- arr:begin`).

### 3.5 Python Validation Engine (`validate_pack`, `validate_all`)
`arr governance validate [--pack PACK]` runs without PowerShell on Windows/macOS/Linux and reports structured issues (`level`: `"error"` | `"warning"`, `path`, `message`):
- **Errors:**
  - Pack directory missing (not installed yet).
  - Workflow references a `domain` not present in `domains/`.
  - Workflow references a `capability` not present in `capabilities/`.
  - Workflow specifies an `output` template that does not exist inside the pack.
  - Broken relative Markdown links (`](path)` escaping project root via traversal or pointing to a nonexistent target).
- **Warnings:**
  - A registered module from `modules.json` is missing its `domains/<module_id>/` folder (advises running `arr governance sync`).
  - Any `.md` file exceeds `MAX_LINES = 300` (advises splitting).
  - Pack `AGENTS.md` exceeds `60` lines (advises keeping concise per Pack Contract).
- Response envelope includes `{"ok": <no errors>, "packs": [...], "issues": [...]}` (with top-level `ok` true when no `"error"` issues exist, while still reporting warnings).

---

## 4. CLI & Core Integration

### 4.1 `core.py` Updates
- **`init_governance(project_id, force=False, dry_run=False)`**:
  - When `dry_run=True`, performs no `mkdir` or file writes; returns `"status": "dry_run"`, `planned_files`, and existing compatibility fields.
  - Continues scaffolding BRG (`business-rules/`, `scripts/brg/`, `.ai/brg/`) plus `.sleuth/`, `.doc/`, `.dbs/` identically when `dry_run=False`.
  - `_build_sleuth_readme`: adds one sentence pointing structured evidence-based investigations to `../.investigation/`.
- **`GovernancePackNotFound(RouterError)`**: mapped to error code `GOVERNANCE_PACK_NOT_FOUND` in `cli._ERROR_CODES`.
- **`_render_context_block(modules, governance_root=...)` / `sync_context(...)`**:
  - When `.requirement-router/governance/AGENTS.md` exists, appends a compact `### Governance Packs` section (2–3 lines referencing `.requirement-router/governance/AGENTS.md` and installed pack directories from `governance.json`) inside `<!-- arr:begin v1 --> ... <!-- arr:end -->`, keeping total block size well under 2 KiB.

### 4.2 `cli.py` Updates (`arr governance`)
- `arr governance init [--project ID] [--dry-run] [--force] [--json]`
  - Calls `core.init_governance(..., dry_run=args.dry_run)` and applies `_base` pack via `engine.pack_add(..., "_base", dry_run=args.dry_run, overwrite_modified=args.force)`, updating `governance.json` and `governance/README.md` pack index (when not dry-run).
- `arr governance pack list [--project ID] [--json]`
  - Lists available built-in packs (`_base`, `investigation`) alongside installed status/version in `governance.json`.
- `arr governance pack add <pack_id> [--project ID] [--dry-run] [--force] [--json]`
  - Installs/updates `<pack_id>`, creates domain folders for all modules in `modules.json`, generates `manifest.json` & `.arr-lock.json`, updates `governance.json` & `governance/README.md` index (and refreshes root `AGENTS.md` if `AGENTS.md` already contains an `arr:begin` block).
- `arr governance sync [--pack PACK] [--project ID] [--dry-run] [--json]`
  - Re-runs `pack_add` for installed pack(s) (creating newly added module domains and regenerating `managed` files while preserving user-modified `seed` files), updates `governance.json` and `governance/README.md`, and refreshes root `AGENTS.md` via `core.sync_context` if root `AGENTS.md` exists with managed markers.
- `arr governance validate [--pack PACK] [--project ID] [--json]`
  - Validates installed pack(s) (or specified `--pack`) against current `modules.json`.
- `arr governance status [--project ID] [--json]`
  - Preserves all existing BRG fields (`initialized`, `rules_count`, `rules`, `configured_module_rules_dirs`, etc.) and adds `packs` (installed packs + `skipped_modified_count` check against `.arr-lock.json`).

---

## 5. Packaging, Versioning & Documentation (P3)

1. **Packaging (`pyproject.toml`, `__init__.py`, `CHANGELOG.md`, `.gitignore`)**:
   - Bump version from `2.1.0` to `2.2.0` in `pyproject.toml` and `src/requirement_router/__init__.py`.
   - Ensure Hatchling includes all template files under `src/requirement_router/governance/packs/` (explicitly verify dotfiles such as `.ai` inside `packs/_base/templates/.ai/` are packaged in wheel builds via `[tool.hatch.build.targets.wheel]` if needed — e.g. `only-include` or `include` rules for `.ai`).
   - Verify `.gitignore` `*docs` never matches anything inside `src/requirement_router/governance/`.
   - Update `CHANGELOG.md` documenting `2.1.0` and `2.2.0`.
2. **Documentation & Skill Integration**:
   - Create `skills/requirement-router/references/governance-packs.md` explaining the pack architecture, progressive context loading order (`AGENTS.md` → `governance/AGENTS.md` → `governance.json` → `.ai/common/GUARDRAILS.md` → `<pack>/AGENTS.md` → `manifest.json` → workflow → domain → capability → `.ai/common/*` → template), and agent safety rules (`--force` requires user approval).
   - Update `skills/requirement-router/SKILL.md`, `skills/requirement-router/references/cli-reference.md`, `README.md`, and repo `AGENTS.md`.
   - Update `agent_adapters.adapter_status()` with a concise `"governance_note"` reminding IDEs that governance packs are indexed via `AGENTS.md` / `governance/AGENTS.md`.

---

## 6. Verification & Regression Strategy

1. **`tests/test_governance_packs.py`** covering all guide cases plus edge cases:
   - `init` idempotency and `--dry-run` (writes zero files when project uninitialized or initialized).
   - `pack list` lists available & installed packs accurately.
   - `pack add investigation` creates `.investigation/` and one `domains/<module-id>/` folder for **every** module in `modules.json` (including `general`), generates valid `manifest.json` and `.arr-lock.json`.
   - Manual modification of a `seed` file (`domains/students/context.md`) followed by re-run puts it in `skipped_modified` and preserves user edits; `--force` overwrites only when explicitly requested.
   - Adding a new module to `modules.json` and running `arr governance sync` adds only the missing domain directory, regenerates `_modules.md` and `manifest.json`, updates `governance/README.md` (`arr-gov:begin`), and updates root `AGENTS.md` (`arr:begin v1`) without colliding markers.
   - `validate` catches: nonexistent capability, workflow domain not in `domains/`, missing output template, missing module domain (warning), broken relative link, file > 300 lines (warning), and `AGENTS.md` > 60 lines (warning).
   - Path traversal attempts in module IDs or relative links fail with `UNSAFE_PATH` / error issue.
   - Unknown pack raises `GOVERNANCE_PACK_NOT_FOUND` (CLI exit code `1`).
   - Backward compatibility: existing `test_init_governance_structure` and `test_governance_cli` continue passing 100%.
   - Wheel build / package data check: verify `packs/_base/templates/.ai/common/GUARDRAILS.md` and `packs/investigation/templates/SKILL.md` are discoverable from `PACKS_DIR`.
2. Full test suite (`unittest discover tests -v`), `ruff check src tests`, and `compileall -q src tests`.
