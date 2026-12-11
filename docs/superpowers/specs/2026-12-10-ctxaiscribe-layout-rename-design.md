# Design Spec: Lean Layout & Rename to `ctxaiscribe` / `ctxscribe` (Patch 6 → 7 → 8)

**Date:** 2026-12-10  
**Status:** Draft for user review  
**Sources:**
- `docs/.sleuth/Idea/idea1/FOLDER-AND-NAMING-ai-agent-router.md`
- `docs/.sleuth/Idea/idea1/layout-lean.patch`

---

## 1. Goal & Phased Scope

Execute the repository transformation in three sequential, verifiable patches:

1. **Patch 6 — Lean Layout Baseline (`layout-lean.patch`)**: Apply the existing lean-layout patch and verify the test suite passes.
2. **Patch 7 — Brand & Technical Rename (`ctxaiscribe` / `ctxscribe`)**: Rename the package, CLI, MCP server/tools, Python module, and project data directory (`.ctxscribe/`), add `ctxscribe migrate`, and preserve backward compatibility via aliases, Python shims, and read-write fallback.
3. **Patch 8 — Context, Analysis & Config Consolidation**: Consolidate agent context files into a single `.ctxscribe/AGENTS.md` with short `@.ctxscribe/AGENTS.md` pointer files, move cached analyses to `.ctxscribe/analysis/<module>/`, unify module/governance configuration into `.ctxscribe/config.json`, and place regenerable artifacts under `.ctxscribe/_generated/`.

Each patch lands cleanly and passes `pytest` before the next begins.

---

## 2. Phase 1 — Patch 6: Apply `layout-lean.patch`

- Apply `docs/.sleuth/Idea/idea1/layout-lean.patch` to the current `HEAD` (`280fbf7`).
- Run `pytest` to confirm all existing and new layout tests pass.
- No design changes to `layout-lean.patch` itself; it establishes the lean baseline (general-only default modules, framework-folder scan filtering, on-demand governance domain scaffolding, removal of placeholder `BR-XXX-001` rules, README-only stubs, and `.ps1` scripts).

---

## 3. Phase 2 — Patch 7: Rename (`ctxaiscribe` / `ctxscribe`) & Migration

### 3.1 Naming Layers

| Layer | Name | Usage |
|---|---|---|
| Brand / Distribution | `ctxaiscribe` | `pyproject.toml` `project.name`, PyPI package, README title |
| Technical / Runtime | `ctxscribe` | Primary CLI (`ctxscribe`), Python package (`src/ctxscribe/`), data dir (`.ctxscribe/`), MCP server (`ctxscribe`), MCP tool prefix (`ctxscribe_*`) |

### 3.2 Package & CLI (`pyproject.toml`)

- Set `name = "ctxaiscribe"` and `packages = ["src/ctxscribe", "src/requirement_router"]`.
- Primary console scripts:
  - `ctxscribe = "ctxscribe.cli:main"`
  - `ctxscribe-mcp = "ctxscribe.server:main"`
  - `ctxscribe-adapter = "ctxscribe.agent_adapters:main"`
- Compatibility aliases (retained for 2 minor versions):
  - `arr = "ctxscribe.cli:main"`
  - `arr-mcp = "ctxscribe.server:main"`
  - `uto-mcp = "ctxscribe.server:main"`
  - `uto-adapter = "ctxscribe.agent_adapters:main"`
- `src/requirement_router/` becomes a thin compatibility shim package re-exporting public symbols and submodules from `ctxscribe` so existing imports (`from requirement_router import core, registry`) continue to work without modification.

### 3.3 Project Data Directory & Read-Write Fallback

- Default `CONFIG_NAME = ".ctxscribe"` for all newly registered projects.
- Introduce a central resolver `resolve_project_config_dir(root: Path) -> tuple[Path, bool]` (returns `(config_dir, is_legacy)`):
  1. If `root / ".ctxscribe"` exists, use it (`is_legacy = False`).
  2. Else if `root / ".requirement-router"` exists, use it with full read-write support (`is_legacy = True`).
  3. Else (new project), return `root / ".ctxscribe"` (`is_legacy = False`).
- When `is_legacy` is `True`, JSON CLI responses include a non-blocking hint (e.g. `"legacy_config_dir": true`, `"migration_hint": "Run 'ctxscribe migrate' to move .requirement-router/ to .ctxscribe/"`).

### 3.4 Per-User Data Directory (`_paths.py`)

- Prefer `ctxscribe` (or `ctxaiscribe` app folder, standardized on `ctxscribe`) under `%LOCALAPPDATA%` (Windows) or `$XDG_DATA_HOME` / `~/.local/share` (POSIX).
- Extend `resolve_data_path(*parts)` fallback to check the existing legacy per-user directory if the new `ctxscribe` path does not exist yet, preserving existing `projects.json` and adapter state without silent data loss.

### 3.5 `ctxscribe migrate` Command

- Syntax: `ctxscribe migrate [--project <id>] [--dry-run] [--json]`
- Behavior:
  1. Validates source `.requirement-router/` exists and target `.ctxscribe/` does not already conflict (idempotent if already migrated).
  2. Moves `.requirement-router/` → `.ctxscribe/` (supports `--dry-run` preview).
  3. Rewrites internal `.requirement-router/` path references inside `modules.json` (or `config.json`) and updates relative links in governance/requirement index files where needed.
  4. Reports migrated paths and updated files in structured JSON output.

### 3.6 MCP Server & Tools (`server.py`)

- Rename `FastMCP("ai-requirement-router")` → `FastMCP("ctxscribe")`.
- Register primary tools with `ctxscribe_*` names (e.g. `ctxscribe_list_projects`, `ctxscribe_list_modules`, `ctxscribe_classify`, `ctxscribe_save`, `ctxscribe_search`, `ctxscribe_analysis_find`, `ctxscribe_analysis_save`, etc.).
- Keep `arr_*` and `uto_*` tool registrations as thin compatibility aliases delegating to the same handlers for 2 minor versions.

### 3.7 Documentation & Templates

- Update `README.md`, `docs/`, `skills/`, and governance templates to reference `ctxscribe` / `ctxaiscribe` and `.ctxscribe/`, noting `arr` / `.requirement-router/` as legacy aliases.

---

## 4. Phase 3 — Patch 8: Context, Analysis & Config Consolidation

### 4.1 Single Canonical `AGENTS.md` + Agent Pointers

- Maintain one canonical managed context file at `.ctxscribe/AGENTS.md`.
- Target agent context files (`.claude/CLAUDE.md`, `.gemini/GEMINI.md`, `.agent/AGENTS.md`, and root `AGENTS.md` when managed by `ctxscribe sync context`) are reduced to a 2–3 line pointer:
  ```markdown
  @.ctxscribe/AGENTS.md
  <!-- ctxscribe:pointer -->
  If your client does not auto-expand `@` file imports, read `.ctxscribe/AGENTS.md` before making changes.
  ```
- This preserves native `@` import in clients like Claude Code while ensuring clients without `@` expansion still receive explicit instructions to read the canonical file.

### 4.2 Analysis Cache Location

- Move canonical analysis storage from `.ctxscribe/governance/.doc/modules/<module>/` to `.ctxscribe/analysis/<module>/` (`<subject>.md` + `<subject>.sources.json`).
- Keep existing Git commit / file hash / web-link TTL freshness checks intact.
- Maintain read fallback for `governance/.doc/modules/<module>/` until `ctxscribe migrate` moves it to `analysis/<module>/`.

### 4.3 Unified `config.json` & `_generated/`

- Consolidate module registry (`modules.json`) and governance metadata (`governance/governance.json`) into `.ctxscribe/config.json` as the single source of truth.
  - Read fallback: if `config.json` does not exist, read `modules.json` + `governance/governance.json` seamlessly.
- Move regenerable outputs (`_index.md`, `_routing-rules.md`, export bundles) into `.ctxscribe/_generated/` so they can be cleanly regenerated or git-ignored without cluttering authored files.
- Extend `ctxscribe migrate` to also upgrade Patch 6/7 layouts (`.doc/modules/` → `analysis/`, `modules.json` + `governance.json` → `config.json`, regenerating `_generated/` and updating `AGENTS.md` pointers), supporting `--dry-run`.

---

## 5. Verification Strategy

- **After Patch 6**: `pytest` passes all tests (including `tests/test_layout.py`).
- **After Patch 7**: Unit & CLI tests cover `ctxscribe` + `arr` aliases, `requirement_router` import shim, `.requirement-router/` read-write fallback with `migration_hint`, `ctxscribe migrate` (`--dry-run` and real), and `ctxscribe_*` + `arr_*` MCP tools.
- **After Patch 8**: Tests cover single `.ctxscribe/AGENTS.md` + pointer generation, `.ctxscribe/analysis/<module>/` read/write/freshness, `config.json` + `_generated/` layout, legacy fallback, and `ctxscribe migrate` end-to-end upgrade.
