---
name: explore
phase: 1
use_when: Data sources, entrypoints, or recent structural changes are unclear.
not_when: A concrete hypothesis and exact code path are already identified.
---

# Capability: Explore (Phase 1)

Map the terrain before forming hypotheses.

## Steps
0. Run `ctxscribe analysis find --query "<flow or screen>" --module <module> --json`; on `use_cached` start from its TL;DR instead of re-reading the code, on `update_incremental` re-read only `stale_sources`.
1. Read `domains/<module>/context.md` and `data-sources.md` for target scope.
2. Locate controllers, services, background jobs, and database tables/views touched by the symptom.
3. Note recent relevant modifications and hand off mapped boundaries to `inquiry` or `sleuth`.
