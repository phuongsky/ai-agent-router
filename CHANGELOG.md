# Changelog

## Unreleased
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
