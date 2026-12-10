# Governance Packs Implementation Plan

> **For agentic workers:** Execute this plan task-by-task using TDD (`tests/test_governance_packs.py`, `tests/test_cli.py`, `tests/test_core.py`). Steps use checkbox (`- [ ]`) syntax for tracking. Note: per `AGENTS.md`, do NOT automatically commit, push, or delete Git changes.

**Goal:** Implement the extensible, template-driven Governance Packs subsystem (`_base` and `investigation` packs) under `src/requirement_router/governance/` with SHA-256 lockfile protection, automatic `manifest.json` generation, Python-only validation, extended `arr governance` CLI, English templates/docs, and packaging at `2.2.0`.

**Architecture:** `src/requirement_router/governance/engine.py` reads real template files from `src/requirement_router/governance/packs/<pack>/templates/`, renders module-level domains via `modules.json`, writes atomically against `.arr-lock.json` (`seed` vs `managed`), builds `manifest.json` from YAML-subset frontmatter, and validates links/domains/capabilities purely in Python. `core.init_governance()` retains existing BRG and `.sleuth`/`.doc`/`.dbs` scaffolding (gaining `--dry-run`) while installing `_base` (`governance/AGENTS.md`, `.ai/common/*`, `governance.json`).

**Tech Stack:** Python 3.11+ standard library only (`hashlib`, `json`, `re`, `pathlib`, `dataclasses`, `unittest`), `mcp>=1.28,<2`, Hatchling wheel packaging, `ruff`.

**Spec:** [docs/superpowers/specs/2026-12-06-governance-packs-design.md](../specs/2026-12-06-governance-packs-design.md)

## Global Constraints

- **English only** for all shipped templates (`_base`, `investigation`), engine messages, manifests, docs, and skills pushed to Git.
- **Standard library only** in `governance/engine.py` — do NOT add PyYAML or other external dependencies.
- **Backward compatibility**: `arr governance init` installs ONLY `_base` (+ existing BRG + `.sleuth`/`.doc`/`.dbs`); `.investigation` is optional via `arr governance pack add investigation`. Existing `test_init_governance_structure` and `test_governance_cli` must continue passing 100%.
- **Domain generalization**: Every module in `modules.json` (including `general`) receives a `domains/<module-id>/` directory in module-aware packs.
- **Seed vs. Managed**: Unmodified `seed` files (matching `.arr-lock.json`) may upgrade; user-modified `seed` files are NEVER overwritten unless `--force` / `overwrite_modified=True` (`skipped_modified`).
- **Marker isolation**: `governance/README.md` uses `<!-- arr-gov:begin packs --> ... <!-- arr-gov:end -->`; NEVER use `<!-- arr:begin` inside `governance/README.md` (reserved for `core.sync_context`).
- **No external writes in tests**: All tests must use `TemporaryDirectory` and mock `core.APP_HOME` / `core.REGISTRY_PATH`.
- **Ruff compliance**: `line-length = 100`, `target-version = "py311"`, `py -3.13 -m ruff check src tests` must pass cleanly.

---

### Task 1: Governance Pack Engine & `GovernancePackNotFound` Exception

**Files:**
- Modify: `src/requirement_router/core.py:23-40`
- Create: `src/requirement_router/governance/__init__.py`
- Create: `src/requirement_router/governance/engine.py`
- Test: `tests/test_governance_packs.py`

**Interfaces:**
- Consumes: `core.RouterError`, `core.UnsafePath`, `core.safe_path`
- Produces:
  - `core.GovernancePackNotFound(RouterError)`
  - `engine.PACKS_DIR`, `engine.GOV_REL`, `engine.LOCK_NAME`, `engine.GOV_META_NAME`, `engine.MAX_LINES`
  - `engine.Planned(dest: str, content: str, kind: str)`
  - `engine.list_available_packs() -> list[dict[str, Any]]`
  - `engine.load_pack(pack_id: str) -> dict[str, Any]`
  - `engine.parse_frontmatter(text: str) -> dict[str, Any]`
  - `engine.plan_pack(pack_id: str, project_id: str, modules: list[dict[str, Any]]) -> list[Planned]`
  - `engine.apply_plan(root: Path, pack_dir: str, plan: list[Planned], *, dry_run: bool = False, overwrite_modified: bool = False) -> dict[str, list[str]]`
  - `engine.build_manifest(pack_root: Path, pack: dict[str, Any]) -> dict[str, Any]`
  - `engine.validate_pack(root: Path, pack_id: str, modules: list[dict[str, Any]]) -> list[dict[str, str]]`
  - `engine.validate_all(root: Path, modules: list[dict[str, Any]], pack_id: str | None = None) -> dict[str, Any]`
  - `engine.pack_add(root: Path, project_id: str, modules: list[dict[str, Any]], pack_id: str, *, dry_run: bool = False, overwrite_modified: bool = False) -> dict[str, Any]`
  - `engine.sync_packs(root: Path, project_id: str, modules: list[dict[str, Any]], pack_id: str | None = None, *, dry_run: bool = False) -> dict[str, Any]`
  - `engine.get_packs_status(root: Path) -> dict[str, Any]`

- [ ] **Step 1: Add `GovernancePackNotFound` to `src/requirement_router/core.py`**

```python
class GovernancePackNotFound(RouterError):
    pass
```

- [ ] **Step 2: Create `src/requirement_router/governance/__init__.py`**

```python
"""Governance pack engine and built-in pack templates."""
```

- [ ] **Step 3: Create `src/requirement_router/governance/engine.py`**

Implement `engine.py` based on `docs/.sleuth/Idea/engine.py` with:
- English docstrings, messages, and generated `_modules.md` headers.
- Strict module ID path-safety check (`if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", mid) or ".." in mid: raise UnsafePath(...)`) before rendering `__module__`.
- Support `_base` pack ID (`r"[a-z_][a-z0-9_-]{1,31}"`) alongside kebab-case user packs, raising `GovernancePackNotFound` when unknown.
- Safe frontmatter parser (`key: value`, `key: [a, b]`, folded `>`/`>-`/`|`).
- `primary_module_id` context variable (`"general"` if present in `modules`, else first module ID, else `"general"`) so default workflows bind cleanly to real registered modules.
- Automatic `governance.json` tracking (`installed_packs`: list of `{"id", "version", "dir", "modules"}`) and `governance/README.md` managed block update using `<!-- arr-gov:begin packs -->` ... `<!-- arr-gov:end -->`.
- `validate_pack` checking:
  - Pack installed on disk (error if missing)
  - Workflow `domains` exist in pack `domains/` (error if missing)
  - Workflow `capabilities` exist in pack `capabilities/` (error if missing)
  - Workflow `output` template exists on disk (error if missing)
  - Registered modules missing `domains/<id>/` (warning)
  - `.md` files exceeding `MAX_LINES = 300` (warning) and `AGENTS.md` exceeding `60` lines (warning)
  - Relative Markdown links pointing outside project root or to non-existent paths (error)
- `get_packs_status(root)` returning installed packs plus `modified_files` count compared against each pack's `.arr-lock.json`.

- [ ] **Step 4: Run syntax check and ruff on Task 1 files**

Run: `py -3.13 -m ruff check src/requirement_router/governance src/requirement_router/core.py`
Expected: `All checks passed!`

---

### Task 2: `_base` Pack Templates & `core.init_governance` / `sync_context` Integration (P0)

**Files:**
- Create: `src/requirement_router/governance/packs/_base/pack.json`
- Create: `src/requirement_router/governance/packs/_base/templates/AGENTS.md`
- Create: `src/requirement_router/governance/packs/_base/templates/.ai/common/GUARDRAILS.md`
- Create: `src/requirement_router/governance/packs/_base/templates/.ai/common/EVIDENCE-STANDARD.md`
- Create: `src/requirement_router/governance/packs/_base/templates/.ai/common/CONFIDENCE-LEVELS.md`
- Create: `src/requirement_router/governance/packs/_base/templates/.ai/common/OUTPUT-STANDARD.md`
- Create: `src/requirement_router/governance/packs/_base/templates/.ai/common/PACK-CONTRACT.md`
- Create: `src/requirement_router/governance/packs/_base/templates/.ai/common/GLOSSARY.md`
- Modify: `src/requirement_router/core.py` (`_build_sleuth_readme`, `_build_top_governance_readme`, `init_governance`, `_render_context_block`, `sync_context`, `get_governance_status`)

**Interfaces:**
- Consumes: `engine.pack_add`, `engine.get_packs_status`, `engine.update_governance_readme_packs_block`
- Produces: `core.init_governance(project_id, force=False, dry_run=False)`, extended `core.get_governance_status(project_id)`, updated `core.sync_context`

- [ ] **Step 1: Author `_base` pack manifest and 7 English template files**
  - `pack.json`: `{"schema_version": 1, "id": "_base", "version": "0.1.0", "dir": ".", "description": "Core shared governance standards and agent entrypoint", "mode": "read-only", "writable": [], "managed": []}`
  - `AGENTS.md`: ≤ 60 lines describing progressive context loading order (`governance.json` → `.ai/common/GUARDRAILS.md` → `<pack>/AGENTS.md` → `<pack>/manifest.json`) and safety boundaries.
  - `.ai/common/*.md`: concise English standards matching Section 6.5 of `GOVERNANCE-PACKS-GUIDE.md` (each well under 150 lines).

- [ ] **Step 2: Update `core.py`**
  - `_build_sleuth_readme`: add line noting structured, evidence-based investigations use `../.investigation/`.
  - `_build_top_governance_readme`: keep existing content and include `<!-- arr-gov:begin packs -->` ... `<!-- arr-gov:end -->` placeholder section listing installed packs.
  - `init_governance(project_id: str, force: bool = False, dry_run: bool = False) -> dict[str, Any]`:
    - When `dry_run=True`, compute `planned_files` (existing missing files or all files if `force=True`) without calling `mkdir` or writing any files on disk, and also call `engine.pack_add(root, project_id, modules_data, "_base", dry_run=True, overwrite_modified=force)`.
    - When `dry_run=False`, scaffold BRG + `.sleuth`/`.doc`/`.dbs` + top README, then apply `_base` pack via `engine.pack_add` and return `"base": base_res` in result dict alongside existing keys.
  - `_render_context_block(modules, root: Path | None = None)`: if `root` has `.requirement-router/governance/AGENTS.md`, append a compact 2–3 line `### Governance` pointer (`Governance entrypoint: .requirement-router/governance/AGENTS.md` + installed non-internal packs from `governance.json`), staying < 2048 bytes.
  - `get_governance_status`: include `"packs"` and `"skipped_modified_count"` from `engine.get_packs_status(root)`.

- [ ] **Step 3: Run existing tests to verify zero regressions**

Run: `& "C:\Users\OS\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m unittest tests.test_core tests.test_cli -v`
Expected: PASS (all existing core & cli tests green)

---

### Task 3: `investigation` Pack Templates (P1)

**Files:**
- Create: `src/requirement_router/governance/packs/investigation/pack.json`
- Create: `src/requirement_router/governance/packs/investigation/templates/README.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/AGENTS.md` (≤ 60 lines)
- Create: `src/requirement_router/governance/packs/investigation/templates/SKILL.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/CHANGELOG.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/methodology.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/workflows/_template.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/workflows/general-root-cause.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/capabilities/README.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/capabilities/{explore,inquiry,sleuth,probe,research}/method.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/domains/_relations.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/domains/__module__/{context,entities,metrics,business-rules,data-sources,red-flags}.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/templates/investigation-report.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/cases/README.md`
- Create: `src/requirement_router/governance/packs/investigation/templates/evals/README.md`

- [ ] **Step 1: Author `pack.json` and top-level pack docs**
  - `pack.json`: `{"schema_version": 1, "id": "investigation", "version": "0.1.0", "dir": ".investigation", "description": "Structured root-cause and evidence-based investigation pack for every business module", "mode": "read-only", "writable": ["cases"], "managed": []}`
  - All Markdown links verified relative to installed `.requirement-router/governance/.investigation/`.
  - `AGENTS.md` strictly ≤ 60 lines specifying exact load order (`../.ai/common/GUARDRAILS.md` → `manifest.json` → `workflows/<name>.md` → `domains/<module>/...` → `capabilities/<cap>/method.md` → `templates/<output>`).

- [ ] **Step 2: Author capabilities (`README.md` + 5 `method.md` files) and workflows (`_template.md`, `general-root-cause.md`)**
  - Each `capabilities/<cap>/method.md` has valid subset YAML frontmatter (`name`, `phase`, `use_when`, `not_when`) and keeps `sleuth` clearly defined as evidence tracing (distinct from `../.sleuth/`).
  - `workflows/general-root-cause.md` uses `domains: [{{primary_module_id}}]`, `capabilities: [explore, inquiry, sleuth, probe]`, `output: templates/investigation-report.md` so it validates cleanly on any project.

- [ ] **Step 3: Author domain templates (`domains/_relations.md` and `domains/__module__/*`) + report/cases/evals**
  - `domains/__module__/business-rules.md` links to `../../../business-rules/rules/{{module_id}}/` (pointer only, no rule duplication).
  - `domains/__module__/data-sources.md` links to `../../../.dbs/README.md` and `../../../../requirements/` without creating broken leaf paths.

---

### Task 4: CLI Extension (`arr governance`) & `GOVERNANCE_PACK_NOT_FOUND` (P2)

**Files:**
- Modify: `src/requirement_router/cli.py:17-27, 225-245, 595-645`

**Interfaces:**
- Subcommands:
  - `arr governance init [--project ID] [--dry-run] [--force] [--json]`
  - `arr governance pack list [--project ID] [--json]`
  - `arr governance pack add PACK_ID [--project ID] [--dry-run] [--force] [--json]`
  - `arr governance sync [--pack PACK] [--project ID] [--dry-run] [--json]`
  - `arr governance validate [--pack PACK] [--project ID] [--json]`
  - `arr governance status [--project ID] [--json]`
- Error mapping: `(core.GovernancePackNotFound, "GOVERNANCE_PACK_NOT_FOUND")` before `(core.RouterError, "ROUTER_ERROR")`.

- [ ] **Step 1: Update `_ERROR_CODES` and `build_parser()` in `src/requirement_router/cli.py`**
  - Add `--dry-run` to `gov_init_p`.
  - Add `pack` subparser with `list` and `add`.
  - Add `sync` and `validate` subparsers under `gov_sub`.

- [ ] **Step 2: Update `_handle_governance(args)` in `src/requirement_router/cli.py`**
  - `init`: calls `core.init_governance(project["id"], force=args.force, dry_run=args.dry_run)` (note `core.init_governance` also handles `_base` pack & `governance.json` & README block!).
  - `pack list`: calls `engine.list_packs_for_project(root)` returning available + installed packs.
  - `pack add`: calls `engine.pack_add(root, project["id"], modules, args.pack_id, dry_run=args.dry_run, overwrite_modified=args.force)`. If root `AGENTS.md` exists and is not dry-run, updates its `arr:begin v1` block via `core.sync_context(project["id"])`.
  - `sync`: calls `engine.sync_packs(root, project["id"], modules, pack_id=args.pack, dry_run=args.dry_run)`, then refreshes root `AGENTS.md` via `core.sync_context(project["id"], dry_run=args.dry_run)`.
  - `validate`: calls `engine.validate_all(root, modules, pack_id=args.pack)`.
  - `status`: calls `core.get_governance_status(project["id"])`.

---

### Task 5: Packaging (`2.2.0`), Agent Adapter Note & Documentation (P3)

**Files:**
- Modify: `pyproject.toml`
- Modify: `src/requirement_router/__init__.py`
- Modify: `CHANGELOG.md`
- Modify: `src/requirement_router/agent_adapters.py`
- Create: `skills/requirement-router/references/governance-packs.md`
- Modify: `skills/requirement-router/SKILL.md`
- Modify: `skills/requirement-router/references/cli-reference.md`
- Modify: `README.md`
- Modify: `AGENTS.md`

- [ ] **Step 1: Bump version to `2.2.0` & verify Hatchling wheel packaging**
  - Update `pyproject.toml` and `src/requirement_router/__init__.py` to `"2.2.0"`.
  - Ensure `[tool.hatch.build.targets.wheel]` explicitly retains dotfiles (`artifacts = ["src/requirement_router/governance/packs/**/.ai/**"]` or test wheel build / `zipfile` inspection so `_base/templates/.ai/common/*.md` are never silently excluded by VCS/dotfile defaults!).
  - Update `CHANGELOG.md` with `2.1.0` and `2.2.0` release notes.

- [ ] **Step 2: Update `agent_adapters.py` and documentation**
  - In `agent_adapters.adapter_status()`, add `"governance_note": "Project governance packs are indexed via AGENTS.md -> .requirement-router/governance/AGENTS.md."`.
  - Create `skills/requirement-router/references/governance-packs.md` documenting `_base`, `.investigation`, `seed` vs `managed` lockfile rules, frontmatter subset, progressive loading order, and `--force` approval rule.
  - Update `SKILL.md`, `cli-reference.md` (adding `pack list`, `pack add`, `sync`, `validate`, `GOVERNANCE_PACK_NOT_FOUND`), `README.md`, and `AGENTS.md`.

---

### Task 6: Comprehensive Test Suite (`tests/test_governance_packs.py`) & Full Verification

**Files:**
- Create: `tests/test_governance_packs.py`
- Modify: `tests/test_cli.py`

- [ ] **Step 1: Write `tests/test_governance_packs.py` covering all 9 guide scenarios + edge cases**
  1. `init` twice idempotency + `init --dry-run` writes zero files.
  2. `pack list` lists `_base` and `investigation` with installed state.
  3. `pack add investigation` creates `.investigation/` and one domain directory for every module in `modules.json` (including `general`), plus `manifest.json` and `.arr-lock.json`.
  4. User modifies `domains/students/context.md`, re-runs `pack add`: file appears in `skipped_modified` and user edits stay intact; `--force` overwrites only when explicitly passed.
  5. Adding a new module (`branches`) then running `sync` adds only `domains/branches/`, regenerates `_modules.md` and `manifest.json`, updates `governance/README.md` (`arr-gov:begin packs`), and updates root `AGENTS.md` (`arr:begin v1`) without breaking markers.
  6. `--dry-run` on `init`, `pack add`, `sync` writes nothing.
  7. `validate` catches: unknown capability, unknown workflow domain, missing output template, module missing domain (warning), broken relative link, file > 300 lines (warning), `AGENTS.md` > 60 lines (warning).
  8. Malicious `module id` (`../../outside`) or link escaping root is blocked with `UNSAFE_PATH` / error.
  9. CLI JSON envelope & exit codes including `GOVERNANCE_PACK_NOT_FOUND` on unknown pack.
  10. Built-in templates discovery check (verifying `.ai/common/GUARDRAILS.md` and `investigation` templates exist cleanly on package path).

- [ ] **Step 2: Run full test suite, linter, compile check, and wheel/package inspection**

Run:
- `& "C:\Users\OS\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m unittest discover tests -v`
- `py -3.13 -m ruff check src tests`
- `& "C:\Users\OS\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m compileall -q src tests`
- `git status --short` (confirming `.gitignore` `*docs` does not ignore any `src/requirement_router/governance/` files!)
