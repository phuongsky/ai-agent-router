# Changelog

## Unreleased
- Modularized monolithic `core.py` into single-responsibility modules (`registry.py`, `scan.py`, `requirements.py`, `context_sync.py`, `brg.py`, `brg_templates.py`, `_fsutil.py`, `secret_filter.py`) while keeping `core.py` as a full compatibility facade.
- Unified cross-platform per-user data directory lookup in `_fsutil.local_state_base()` (`LOCALAPPDATA` on Windows, `XDG_DATA_HOME`/`~/.local/share` on POSIX) across `agent_adapters.py`, `token_optimizer.py`, and `registry.py`.
- Added codebase-wide discovery & hidden-folder defaults (`.agent/AGENTS.md`, `.claude/CLAUDE.md`, `.gemini/GEMINI.md`, etc.) with relative `@...` imports for `arr sync context` and dynamic `_index.md` links.
- Added standalone `arr-investigation` skill for short diagnostic prompts (`arr-investigation/ <question>`) auto-saving to `.requirement-router/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`.
- Trimmed `skills/requirement-router/SKILL.md` for progressive disclosure, consolidated adapter guides into `adapters/README.md`, added `SECURITY.md`, expanded `CONTRIBUTING.md`, rewrote `README.md` concisely in English, translated/updated `docs/usage.md` in English, moved `install-windows.ps1` to `scripts/`, and removed redundant `requirements.txt` and `run-tests.ps1`.
- Expanded `.github/workflows/ci.yml` to run matrix `[ubuntu-latest, windows-latest, macos-latest]` × Python `3.11–3.13` with `pytest`, `ruff`, `mypy src`, and wheel build verification.
- Fixed lost updates when several agents run `arr save`/`arr register`/governance sync at once: shared `_fsutil` (unique temp file + fsync + `os.replace`) and cross-process file locks.
- Secret handling is now one module (`secret_filter`): broader secret file names, and `arr token search` redacts likely secrets in snippets. Without `UTO_WORKSPACES`, workspaces are limited to the current directory and registered projects.
- `arr register` no longer ignores the whole `.requirement-router/` directory (that blocked Git sharing); it ignores only temp/lock/scratch files. An existing `.requirement-router/` entry is respected as a private-mode choice.
- REQ id prefix stays 3 letters but is lengthened when two modules would collide (e.g. `student-attendance` / `student-grade`); numbering continues from legacy ids.
- Duplicate detection by substring now applies only to requests of 8+ words, so short requests are no longer blocked.
- Removed the overly broad `*docs` entry from `.gitignore`; fixed mypy issues in `analysis.py`.
- Added `arr analysis` (`find`, `check`, `save`, `list`, `index`) and MCP tools `arr_analysis_find/check/save`:
  one canonical, freshness-checked analysis per subject under `.requirement-router/governance/.doc/modules/`,
  shared by all agents instead of a `report.md` per chat. Sources can be code (Git blob ids, with a
  line-level delta), documents kept in the repo (`.docx`, `.pdf`, ... by sha256) and web links (TTL,
  optional online check). Cache hits record estimated token savings in UTO stats.
- Added `VERSION_CONFLICT` error code; `arr sync context` block and `AGENTS.md` now carry the analysis-cache rule.

## 2.2.0
- Added extensible Governance Packs subsystem (`src/requirement_router/governance/`) with SHA-256 lockfile tracking (`.arr-lock.json`), `seed` vs. `managed` file protection, YAML-subset frontmatter parser, and disk-driven `manifest.json` generation.
- Added built-in `_base` pack (auto-installed by `arr governance init`) with `.requirement-router/governance/AGENTS.md` and shared `.ai/common/` standards (`GUARDRAILS.md`, `EVIDENCE-STANDARD.md`, `CONFIDENCE-LEVELS.md`, `OUTPUT-STANDARD.md`, `PACK-CONTRACT.md`, `GLOSSARY.md`).
- Added optional `investigation` pack (`arr governance pack add investigation`) scaffolding workflows, 5 reusable capabilities (`explore`, `inquiry`, `sleuth`, `probe`, `research`), and per-module domain profiles from `.requirement-router/modules.json`.
- Extended `arr governance` CLI with `init --dry-run`, `pack list`, `pack add`, `sync`, `validate`, expanded `status`, and error code `GOVERNANCE_PACK_NOT_FOUND`.

## 2.1.0
- Added codebase scanning (`arr scan`), append-only module registration (`arr add-modules`), Git sharing/context sync (`arr sync status`, `arr sync context`), Markdown bundle export (`arr export`), and module analysis plans (`arr plan`).
- Added Business Rule Governance (`arr governance init/status`) alongside `.sleuth/`, `.doc/`, `.dbs/`, `_index.md`, and `_routing-rules.md`.
- Added local-first Universal Token Optimizer (`arr token` / `arr uto` + `uto_*` MCP tools) and Universal Agent Adapter (`arr adapter detect/generate/apply/rollback/status`).

## 2.0.0
- Reframed as IDE-agnostic community edition.
- Added portable Agent Skill and AGENTS.md.
- Added adapters for Claude Code, Cursor, Windsurf, VS Code Copilot, Codex, Antigravity,
  and generic MCP-compatible clients.
- Added package metadata, CLI, tests, safer path validation, and duplicate fingerprinting.
- Retained local-first Markdown + Git storage and multi-project registry.
