---
name: sleuth
phase: 3
use_when: Tracing execution paths, queries, logs, and rule enforcement to gather direct evidence.
not_when: The domain boundaries and symptom have not been scoped yet.
---

# Capability: Sleuth — Evidence Tracing (Phase 3)

Trace execution step-by-step and collect verifiable direct evidence (code lines, SQL logic, assertions).
Note: This capability performs structured evidence tracing; informal architectural ideas live in `../../../.sleuth/`.

## Steps
1. Follow the request/job lifecycle from entrypoint to persistence layer (read-only).
2. Check known failure patterns in `domains/<module>/red-flags.md`.
3. Separate observed facts (file + line/symbol) from inferences per `../../../.ai/common/EVIDENCE-STANDARD.md`.
