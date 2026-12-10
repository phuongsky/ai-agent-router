# Design Spec — Analysis Cache (`arr analysis`)

**Date:** 2026-12-08  
**Scope:** Implement the Analysis Cache subsystem from [analysis-cache.patch](file:///e:/Project/ai-requirement-router-ce/docs/.sleuth/Idea/analysis-cache.patch) (Option A: full patch + sync with `USAGE_GUIDE.MD`, MCP tool count docs, and `AGENTS.md` 2 KiB context block budget).

---

## 1. Purpose
Prevent multiple AI agent sessions (Antigravity, Claude Code, Codex, Cursor) from repeatedly re-reading the same source files or creating redundant `report.md`/`analysis.md` files in the working directory when asked how existing code, menus, screens, or flows work.

## 2. Storage Layout
- Canonical analyses: `.requirement-router/governance/.doc/modules/<module>/<subject>.md` (requires `## TL;DR` section ≤ 40 lines; YAML-subset frontmatter with `subject`, `module`, `title`, `aliases`, `version`, `analyzed_at`, `analyzed_by`, `commit`).
- Source fingerprint sidecar: `.requirement-router/governance/.doc/modules/<module>/<subject>.sources.json`.
- Module index: `.requirement-router/governance/.doc/modules/_index.md` (regenerated on `save` / `index`).
- Sources are referenced in place (code via `git hash-object` or `sha256` fallback, repo binary docs via `sha256`, public `http(s)` URLs via TTL + opt-in `--online`/`--fetch-urls`), never copied into `.doc/`.

## 3. Core Architecture (`src/requirement_router/analysis.py`)
- `find_analysis(project_id, query, module=None, limit=5)` → diacritic/case-insensitive scoring over `subject`, `title`, `aliases`, `module` → returns `decision`: `use_cached` | `update_incremental` | `analyze_new`. Records upper-bound token savings (`analysis_cache_hit`) into UTO SQLite stats on fresh hits.
- `check_analysis(project_id, subject, module=None, online=False)` → compares stored source baselines against current working tree/URLs and builds `git diff` deltas for changed code files.
- `save_analysis(...)` → advisory cross-process file lock (`O_CREAT | O_EXCL`, stale reclamation after 60s), optimistic concurrency guard via `--base-version` (`VersionConflict` / `VERSION_CONFLICT`), atomic write (`.md` written before `.sources.json` so partial failures fall back to `stale`).
- `list_analyses(...)` and `rebuild_index(...)`.

## 4. Integration Points
- **CLI (`src/requirement_router/cli.py`)**: `arr analysis {find,check,save,list,index}` + `VERSION_CONFLICT` error mapping.
- **MCP (`src/requirement_router/server.py`)**: `arr_analysis_find`, `arr_analysis_check`, `arr_analysis_save` (expanding exposed MCP tools from 10 to 13: 8 `arr_*` + 5 `uto_*`).
- **Context Sync (`src/requirement_router/core.py`)**: Add compact Analysis Cache rule inside `_render_context_block` while keeping total `block_bytes <= 2048` even alongside `Investigation Shorthand`.
- **Governance Templates & Skills**: Update `AGENTS.md`, `_base/templates/AGENTS.md`, `investigation/templates/{AGENTS.md,capabilities/explore/method.md,domains/__module__/data-sources.md}`, `skills/arr-investigation/SKILL.md`, `skills/requirement-router/{SKILL.md,references/analysis-cache.md,references/cli-reference.md}`.
- **Docs**: Update `CHANGELOG.md`, `README.md`, and `USAGE_GUIDE.MD`.

## 5. Verification Plan
- `tests/test_analysis.py` (`AnalysisGitTests` + `AnalysisNoGitTests`).
- Verify `tests/test_governance_packs.py` (including `AGENTS.md` `block_bytes <= 2048` when `.investigation` + analysis cache lines are both active).
- Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"` and `ruff check src tests`.
