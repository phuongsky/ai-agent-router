# Governance Pack Contract (`PACK-CONTRACT`)

Every governance pack under `.requirement-router/governance/` must satisfy this contract so tools (`arr governance validate`) and AI agents handle all packs uniformly.

## 1. Directory & Identity Rules

1. **Dot-prefixed directory**: Each pack lives at `.requirement-router/governance/.<pack-name>/` (lowercase kebab-case, e.g. `.investigation`).
2. **Required pack root files**:
   - `README.md` — Human-readable purpose, layout, and onboarding guide.
   - `AGENTS.md` — Agent load order and pack rules (**strictly ≤ 60 lines**).
   - `manifest.json` — Machine-generated (`managed`) index derived from frontmatter and directory layout.
   - `CHANGELOG.md` — Pack version history.
3. **Declared permissions**: `pack.json` must specify `mode` (`read-only` by default) and `writable` (explicit subdirectory whitelist such as `["cases"]`).

## 2. Content & Maintenance Rules

4. **Single Source of Truth (no duplication)**: Never copy business rules, schemas, or requirements into a pack. Link relatively to [`business-rules/`](../../business-rules/README.md), [`.dbs/`](../../.dbs/README.md), and [`modules.json`](../../../modules.json) (requirements reside in `.requirement-router/requirements/`).
5. **Inherit common standards**: Follow all rules in `.ai/common/`. Packs may tighten guardrails but never relax them.
6. **File focus & size**: Keep every `.md` file **≤ 300 lines** with a single clear responsibility.
7. **Relative project-scoped links**: All Markdown links inside a pack must stay within the project root and resolve cleanly on disk.
8. **Template isolation**: Adding a new pack must only require adding a folder under `src/requirement_router/governance/packs/` without modifying `core.py` or `engine.py`.
