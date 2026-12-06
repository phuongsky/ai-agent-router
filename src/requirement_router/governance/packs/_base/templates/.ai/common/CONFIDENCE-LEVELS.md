# Confidence Levels

Use this four-level scale whenever reporting findings, classifications, or investigation conclusions.

| Level | Criteria | Required Action |
|---|---|---|
| **High** | Confirmed by ≥ 2 independent pieces of direct evidence (e.g., source code trace + reproduced test or DB invariant check) with no contradicting observations. | Present conclusion and targeted remediation steps. |
| **Medium** | Supported by 1 strong direct observation plus corroborating indirect signals; minor runtime branches unverified. | State conclusion alongside explicit list of unverified branches or edge cases. |
| **Low** | Relying mostly on indirect evidence, static inspection without reproduction, or ambiguous symptoms. | Frame strictly as a working hypothesis; list concrete verification probes before taking action. |
| **Insufficient Data** | Missing logs, access, runtime state, or conflicting signals prevent forming a defensible hypothesis. | Stop analysis, report the exact information gap, and request the needed artifact or test run. |
