---
name: general-root-cause
description: >
  Baseline root-cause investigation workflow for unexpected system errors,
  regressions, or cross-module data anomalies.
triggers: [root cause, unexpected error, regression, anomaly, diagnose]
inputs: [symptom, timeframe]
domains: [{{primary_module_id}}]
capabilities: [explore, inquiry, sleuth, probe, research]
output: .templates/investigation-report.md
---

# General Root-Cause Workflow

## 1. Objective
Diagnose an unexpected behavioral regression, exception, or cross-module anomaly with verifiable evidence before recommending fixes.

## 2. Targeted Domain Files
- `context.md` and `red-flags.md` for scope and known pitfalls
- `business-rules.md` and `data-sources.md` for canonical constraints

## 3. Output
Write findings to `cases/<YYYY-MM-DD>-<slug>/report.md` using `.templates/investigation-report.md`.
