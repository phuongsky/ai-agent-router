# Governance Workspace — Agent Instructions (`{{project_id}}`)

> Keep context minimal: read `governance.json` and follow links instead of loading whole directories.

## 1. Progressive Load Order

1. Read [`governance.json`](governance.json) to see installed packs and active modules.
2. Read [`.ai/common/GUARDRAILS.md`](.ai/common/GUARDRAILS.md) before inspecting code, data, or rules.
3. For Business Rule Governance, follow [`.ai/brg/BRG-MASTER.md`](.ai/brg/BRG-MASTER.md) and [`business-rules/RULE-INDEX.md`](business-rules/RULE-INDEX.md).
4. For any installed pack (for example `.investigation/`), open `<pack>/AGENTS.md` → `<pack>/.manifest.json` → only the specific workflow, domain files, and capability `method.md` needed for the task.
5. Before writing a report, review [`.ai/common/EVIDENCE-STANDARD.md`](.ai/common/EVIDENCE-STANDARD.md), [`.ai/common/CONFIDENCE-LEVELS.md`](.ai/common/CONFIDENCE-LEVELS.md), and [`.ai/common/OUTPUT-STANDARD.md`](.ai/common/OUTPUT-STANDARD.md).

## 2. Hard Boundaries

- **Default mode is read-only**: do not modify application code, schemas, or existing business rules during governance/investigation tasks.
- **Only write inside declared writable directories** listed by each pack (`pack.json` / `.manifest.json`).
- **Protect PII and secrets**: never copy credentials, API keys, phone numbers, emails, or production records into reports or memory.
- **Sync instead of hand-editing managed files**: after adding modules to `.ctxscribe/modules.json`, run `ctxscribe governance sync --json` and `ctxscribe governance validate --json`.
- **Ask before `--force`**: never run `ctxscribe governance ... --force` without explicit user approval.

## 3. Reuse Before Re-Analyzing

- Before analyzing how existing code, a screen, a flow or a module works, run `ctxscribe analysis find --query "<keywords>" --json` and follow its `decision` (`use_cached` → answer from the TL;DR; `update_incremental` → re-read only `stale_sources`; `analyze_new` → analyze, then `ctxscribe analysis save`).
- One canonical file per subject lives in `.ctxscribe/analysis/<module>/`. Never create `report.md` / `analysis.md` in the working directory.
- Sources (code, `.docx`/`.pdf` kept in the repo, web links) are referenced with `--source`, never copied into `.doc/`.
