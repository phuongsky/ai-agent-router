---
name: workflow-name
description: Concise single-sentence description of when to use this workflow.
triggers: [keyword one, keyword two]
inputs: [entity_id, timeframe]
domains: [module_id]
capabilities: [explore, inquiry, sleuth, probe]
output: .templates/investigation-report.md
---

# Workflow Template

Copy this file to `workflows/<module>-<issue>.md` (keep frontmatter scalar/inline-list subset; no `#` comments in frontmatter), then run `ctxscribe governance validate --pack investigation --json`.

## Execution Notes
1. Load listed `domains/<module>/` files first.
2. Execute declared `capabilities` sequentially in read-only mode.
3. Emit final report to `cases/<YYYY-MM-DD>-<slug>/report.md`.
