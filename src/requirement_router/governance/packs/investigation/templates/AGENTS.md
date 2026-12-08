# Investigation Pack — Agent Entry (`{{project_id}}`)

> Load only what the active case requires; never preload all domain folders.

## 1. Load Order

1. Read [`../.ai/common/GUARDRAILS.md`](../.ai/common/GUARDRAILS.md) before reading source code or data.
2. Open `manifest.json` in this directory and match the user request against workflow `triggers`.
3. Open only the matched workflow (`workflows/<name>.md`).
4. Open only the `domains/<module>/` files needed by that workflow.
5. Open each referenced `capabilities/<cap>/method.md` as you enter its phase.
6. Before writing output, check [`../.ai/common/EVIDENCE-STANDARD.md`](../.ai/common/EVIDENCE-STANDARD.md), [`../.ai/common/CONFIDENCE-LEVELS.md`](../.ai/common/CONFIDENCE-LEVELS.md), and [`../.ai/common/OUTPUT-STANDARD.md`](../.ai/common/OUTPUT-STANDARD.md).

## 2. Pack Rules

- **Mode**: `read-only` across code, schemas, and business rules.
- **Writable path**: write case artifacts only inside `cases/<YYYY-MM-DD>-<slug>/` (`report.md`, `evidence.md`).
- **Reuse first**: before the `explore` phase run `arr analysis find --query "<flow or screen>" --json`; reusable "how it works" knowledge is saved with `arr analysis save` (in `../.doc/modules/`), not inside the case report.
- **Distinguish from `.sleuth/`**: structured investigations run here; ad-hoc architectural notes remain in `../.sleuth/`.
