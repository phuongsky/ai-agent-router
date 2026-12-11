# Investigation Capabilities

Capabilities are reusable, module-agnostic investigation methods. Workflows sequence capabilities based on the evidence gap; capabilities must never hardcode module names.

| Capability | Phase | Use When | Do Not Use When |
|---|---|---|---|
| [`explore`](explore/method.md) | 1 | Entrypoints, tables, or data flows are unknown | Exact root-cause hypothesis is already clear |
| [`inquiry`](inquiry/method.md) | 2 | Symptoms, actors, or expected rules are ambiguous | Exact reproduction steps and rule constraints are confirmed |
| [`sleuth`](sleuth/method.md) | 3 | Tracing direct evidence through code, queries, logs, and rules (evidence tracing; manual notes remain in `../../.sleuth/`) | No starting domain, symbol, or symptom has been scoped yet |
| [`probe`](probe/method.md) | 4 | Need safe read-only verification checks or targeted tests to confirm/refute a hypothesis | Gathering basic background context |
| [`research`](research/method.md) | 5 | Comparing options, industry patterns, or synthesizing final evidence report | Primary codebase evidence has not been inspected yet |
