---
name: probe
phase: 4
use_when: One or more candidate root causes exist and need read-only verification or test reproduction.
not_when: Exploration and rule verification have not identified concrete hypotheses yet.
---

# Capability: Probe (Phase 4)

Confirm or falsify each candidate hypothesis using safe, non-destructive verification.

## Steps
1. Run read-only checks or isolated unit/regression tests in a temporary or local test harness.
2. Verify edge cases, nullability, branch scoping, and timezone/rounding boundaries.
3. Preserve full error messages and stack traces; downgrade confidence if a key branch could not be probed.
