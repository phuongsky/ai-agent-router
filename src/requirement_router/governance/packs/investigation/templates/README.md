# Investigation Pack (`.investigation`) — `{{project_id}}`

> Structured, evidence-based root-cause analysis for every registered module.

## 1. Purpose

This pack organizes technical and business investigations using a repeatable 5-phase lifecycle (`Explore → Inquiry → Sleuth → Probe → Research/Report`). Unlike [`../.sleuth/`](../.sleuth/README.md) (used for manual notes and architectural ideas), `.investigation/` links workflows, module domains, and reusable capabilities through an auto-generated `manifest.json`.

## 2. Directory Overview

- [`AGENTS.md`](AGENTS.md) — Agent entry instructions and progressive load order.
- [`methodology.md`](methodology.md) — 5-phase investigation lifecycle.
- [`capabilities/README.md`](capabilities/README.md) — Module-agnostic methods (`explore`, `inquiry`, `sleuth`, `probe`, `research`).
- [`workflows/_template.md`](workflows/_template.md) — Authoring template for adding new scenario workflows.
- [`domains/_modules.md`](domains/_modules.md) — Auto-generated table of module domains from `modules.json`.
- [`cases/README.md`](cases/README.md) — Output directory (`cases/<YYYY-MM-DD>-<slug>/report.md`), the only writable path in this pack.

## 3. Maintenance Commands

- Add domain folders after updating `modules.json`: `arr governance sync --json`
- Validate links, frontmatter, and domains: `arr governance validate --pack investigation --json`
