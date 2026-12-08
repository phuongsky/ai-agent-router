---
name: arr-investigation
description: >-
  Use when the user starts a message with arr-investigation/ or
  /arr-investigation, or asks to investigate root causes, production anomalies,
  metric discrepancies, unexpected behaviors, or cross-module regressions in a
  project without modifying application code.
---

# ARR Investigation

Run structured, read-only root-cause investigations using `.requirement-router/governance/.investigation/` and automatically save the final report into `cases/<YYYY-MM-DD>-<slug>/report.md` — even when the user only gives a short prompt such as:

```text
arr-investigation/ tại sao tỷ lệ chuyên cần lớp học hiển thị sai ở module classes
```

Never require the user to mention `.investigation/` or `cases/` in their prompt.

## 1. Parse the Short Prompt

Extract three things from any `arr-investigation/ <prompt>`, `/arr-investigation <prompt>`, or natural-language investigation request:

1. **Question / Symptom:** The anomaly, bug symptom, or metric mismatch to explain.
2. **Target Module Hint (optional):** Any explicit module name/ID mentioned (e.g., `module classes` → `classes`). If omitted, resolve it semantically from registered modules.
3. **Output Slug & Date:** Build `<YYYY-MM-DD>-<slug>` using today's local date and a concise lowercase ASCII kebab-case slug (e.g., `2026-12-06-classes-attendance-rate-mismatch`).

## 2. Bootstrap Project & `.investigation/` Automatically

Prefer `arr` on `PATH`; otherwise use `uvx --from git+https://github.com/phuongsky/ai-agent-router arr`. Always pass `--json` and inspect `data`.

1. **Ensure project registration:** If `.requirement-router/modules.json` is missing (or `arr list-modules --json` returns `PROJECT_UNRESOLVED`), run:
   ```bash
   arr register . --json
   ```
2. **Ensure Governance & Investigation pack exist:**
   - If `.requirement-router/governance/` does not exist, run `arr governance init --json`.
   - If `.requirement-router/governance/.investigation/` does not exist, run:
     ```bash
     arr governance pack add investigation --json
     ```
3. **Ensure target module domain exists:**
   - Check `.requirement-router/governance/.investigation/domains/_modules.md` or `arr list-modules --json`.
   - If the module exists in `modules.json` but `domains/<module-id>/` is missing under `.investigation/`, run:
     ```bash
     arr governance sync --json
     ```
   - Never pass `--force` without explicit user approval.

## 3. Strict Progressive Load Order

Never preload the entire `.requirement-router/governance/` directory. Load only what this case needs, in this order:

1. Read `.requirement-router/governance/.ai/common/GUARDRAILS.md` before inspecting source code or data.
2. Read `.requirement-router/governance/.investigation/AGENTS.md` and `.requirement-router/governance/.investigation/manifest.json`.
3. Match the prompt against workflow `triggers` in `manifest.json` (fall back to `workflows/general-root-cause.md` when no specialized workflow matches) and read **only** that workflow file.
4. Read **only** the `domains/<module-id>/` files required by that workflow (typically `context.md`, `red-flags.md`, `business-rules.md`, `data-sources.md`, plus `entities.md` or `metrics.md` if investigating data models or KPIs). Also check linked files in `../business-rules/` and `../.dbs/` when referenced.
5. Follow `.requirement-router/governance/.investigation/methodology.md` across its phases, opening each referenced `capabilities/<cap>/method.md` (`explore`, `inquiry`, `sleuth`, `probe`, `research`) only as you enter that phase.
   - **Reuse first:** before reading code to understand a flow, run `arr analysis find --query "<flow or screen>" --module <module-id> --json` and follow its `decision`; reusable "how it works" knowledge discovered during the case is persisted with `arr analysis save` (separate from the case report, in `.doc/modules/`). See `skills/requirement-router/references/analysis-cache.md`.
   - For read-only code lookup or noisy log analysis, prefer `arr token search --query "..." --workspace . --json` and `arr token optimize --file <log> --json` to save tokens while preserving stack traces, SQL errors, and assertions.
6. Before writing output, read:
   - `.requirement-router/governance/.ai/common/EVIDENCE-STANDARD.md`
   - `.requirement-router/governance/.ai/common/CONFIDENCE-LEVELS.md`
   - `.requirement-router/governance/.ai/common/OUTPUT-STANDARD.md`
   - `.requirement-router/governance/.investigation/templates/investigation-report.md`

## 4. Default Output Destination (Auto-Save to `cases/`)

Always save findings inside the only writable directory of the pack:

- Primary report:
  `.requirement-router/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`
- Optional sanitized trace/log details (when helpful for long command outputs or query traces):
  `.requirement-router/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/evidence.md`

Write the report in the user's language while preserving template sections, direct evidence citations (`file:line`, verified symbol names, observed query/test output), confidence level, and hypothesis status (`Confirmed` / `Disproved` / `Inconclusive`).

## 5. Report Back & Hard Boundaries

- **Read-only code & rules:** NEVER edit application source code, database schemas, migrations, or existing `business-rules/`.
- **Do NOT auto-run `arr save`:** Investigating an `arr-investigation/` bug/anomaly is diagnostic, not a requirement-capture command. Only run `arr save` later if the user explicitly asks to record a fix/requirement from the findings.
- **No fabricated claims:** State only file paths, symbols, queries, and command outputs directly observed in this session; mark inferences explicitly.
- **Protect secrets & PII:** Never copy `.env*` values, API keys, credentials, emails, phone numbers, or raw production records into `report.md` or `evidence.md`.
- **No automatic Git writes:** Never commit, push, or delete Git changes on your own.
- **Reply concisely:** Summarize root cause(s), confidence level, key evidence (`file:line`), and clickable links to the saved `report.md` (and `evidence.md` if created).
