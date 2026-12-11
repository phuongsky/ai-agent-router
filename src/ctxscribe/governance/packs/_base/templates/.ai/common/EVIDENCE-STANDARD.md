# Evidence Standard

Every finding, impact statement, or root-cause claim must separate **Facts**, **Inferences**, and **Assumptions**.

## 1. Evidence Classification

| Class | Definition | Examples |
|---|---|---|
| **Direct Evidence** | Observed directly in source files, executed test output, database constraints, or error stack traces. | `StudentService.cs:142` missing branch filter; failing assertion in `test_core.py`; SQL constraint error log. |
| **Indirect Evidence** | Corroborating signal that does not prove causation on its own. | Recent commit timing, configuration mismatch in staging vs. production, log frequency spike without trace. |

## 2. Citation Requirements

- Always record **source path + line/symbol** (or command run) and **observation timestamp**.
- Distinguish clearly in every report:
  1. **Observed Fact** — verbatim or directly verified behavior.
  2. **Inference** — logical conclusion derived from multiple direct facts.
  3. **Unverified Assumption** — hypothesis that still requires validation.
- Never present an inference or assumption as a verified fact.
