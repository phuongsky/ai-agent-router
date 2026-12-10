# Design Spec — Hardening, `core.py` Modularization & Docs Overhaul

**Date:** 2026-12-10  
**Scope:** Integrate [hardening-fixes.patch](file:///e:/Project/ai-requirement-router-ce/docs/.sleuth/Idea/idea2/hardening-fixes.patch), [cleanup-skill.patch](file:///e:/Project/ai-requirement-router-ce/docs/.sleuth/Idea/idea2/cleanup-skill.patch), concise English `README.md` + `docs/usage.md`, and audit items **B7**, **B8**, **B9**.

---

## 1. Security & Concurrency Hardening + Cross-Platform Data Dirs (B1–B7, B10–B11)
- Shared `_fsutil.py`: crash-safe `atomic_write_text()` (unique `mkstemp` + `flush` + `fsync` + `os.replace`), cross-process `file_lock()` (`fcntl`/`msvcrt`), and unified `platform_data_base()` (`LOCALAPPDATA` on Windows, `XDG_DATA_HOME`/`~/.local/share` on Linux, `XDG_DATA_HOME`/`~/Library/Application Support` on macOS).
- Shared `secret_filter.py`: single `is_secret_name()` + `redact_text()` used by `core`/`scan`/`analysis`/`token_optimizer`; default `safe_workspace()` restricted to CWD + registered projects when `UTO_WORKSPACES` is unset.
- Git-first `.gitignore`: `ensure_gitignore_entry()` ignores transient lock/temp artifacts (`*.arr-tmp`, `*.lock`, `new_modules.json`) while respecting explicit pre-existing `.requirement-router/`. Remove `*docs` from repo `.gitignore`.
- Collision-safe `_id_prefix()` and `>= 8`-token containment duplicate check.
- Fix `mypy` typing in `analysis.py` (`meta: dict[str, Any]`, `url_entry`).

## 2. Modular Split of `core.py` (B8)
Split monolithic `core.py` into single-responsibility modules while preserving `requirement_router.core` as a compatibility facade so all callers and test mocks (`mock.patch.object(core, "APP_HOME"|"REGISTRY_PATH"|...)`) keep working seamlessly:
- `_fsutil.py` — file locks, atomic writes, platform data base paths
- `registry.py` — errors, normalizers, project registry, `register_project`, `.gitignore`, `safe_path`, `get_modules`, `add_modules`
- `scan.py` — `infer_modules_from_scan`, `scan_project`, candidate role detection
- `requirements.py` — `classify`, `_id_prefix`, `_next_id`, `_is_contained_duplicate`, `save_requirement`, `search_requirements`, `export_requirements`, analysis plans, `_index.md`, `_routing-rules.md`
- `context_sync.py` — `find_context_files`, `resolve_primary_agents_path`, `sync_context`, `get_sync_status`
- `brg.py` — Business Rule Governance templates, `init_governance`, `get_governance_status`
- `core.py` — re-exports & dynamic `APP_HOME` / `REGISTRY_PATH` accessors

## 3. Repository Cleanup, English Docs & Cross-Platform CI (cleanup + B9)
- Trim `skills/requirement-router/SKILL.md` (~73 lines), consolidate `adapters/*/README.md` into `adapters/README.md` (updated for `.agent/AGENTS.md` / `.claude/CLAUDE.md` / `.gemini/GEMINI.md` and 13 MCP tools), add `SECURITY.md`, move `install-windows.ps1` → `scripts/install-windows.ps1`, delete `requirements.txt` and `run-tests.ps1`.
- Rewrite `README.md` (~100 lines, concise English matching `README.proposed.md` structure) linking directly to `docs/usage.md`, `skills/requirement-router/references/*.md`, `adapters/README.md`, `SECURITY.md`, `CONTRIBUTING.md`, and `CHANGELOG.md` without duplicating files.
- Convert `USAGE_GUIDE.MD` → `docs/usage.md` in clear, beginner-friendly English covering all current features (`arr save/search/plan/index`, `arr sync`, `arr governance` + `arr-investigation/`, `arr analysis`, `arr token`, `arr adapter`).
- Expand `.github/workflows/ci.yml` to matrix `[ubuntu-latest, windows-latest, macos-latest]` × `["3.11", "3.12", "3.13"]` with tests, `ruff`, `mypy src`, and wheel build verification.
