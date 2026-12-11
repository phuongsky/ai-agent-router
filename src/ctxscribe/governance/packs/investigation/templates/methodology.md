# Investigation Methodology

Structured investigations follow five progressive phases so agents gather verifiable evidence before forming conclusions:

1. **Phase 1 — Explore** ([`capabilities/explore/method.md`](capabilities/explore/method.md)): Map relevant modules, entrypoints, entities, and recent changes when the scope is unclear.
2. **Phase 2 — Inquiry** ([`capabilities/inquiry/method.md`](capabilities/inquiry/method.md)): Clarify symptoms, timeframe, expected business rule behavior, and affected actors.
3. **Phase 3 — Sleuth** ([`capabilities/sleuth/method.md`](capabilities/sleuth/method.md)): Trace execution paths, queries, logs, and invariants to collect direct evidence.
4. **Phase 4 — Probe** ([`capabilities/probe/method.md`](capabilities/probe/method.md)): Design safe read-only verification checks or targeted test assertions to confirm or falsify each hypothesis.
5. **Phase 5 — Research & Report** ([`capabilities/research/method.md`](capabilities/research/method.md)): Synthesize findings against [`../.ai/common/OUTPUT-STANDARD.md`](../.ai/common/OUTPUT-STANDARD.md) and save to `cases/<YYYY-MM-DD>-<slug>/report.md`.
