# Common AI Guardrails

These guardrails apply to every governance pack in `.requirement-router/governance/`. Packs may add stricter domain constraints, but may never weaken these rules.

1. **Read-Only Default**
   - Investigation and governance packs inspect code, schemas, logs, and rules in read-only mode.
   - Write outputs only inside directories explicitly declared in the pack's `writable` list (e.g., `cases/`).
2. **PII & Secret Protection**
   - Refer to records by anonymized or internal IDs rather than personal names, phone numbers, emails, or addresses unless strictly required locally.
   - Never export production records, credentials, API keys, or connection strings outside the repository.
3. **No Fabrication or Speculation**
   - Never guess missing requirements, business rules, database schemas, or root causes.
   - If evidence is contradictory or incomplete, halt and state exactly what is missing or ask a clarifying question.
4. **Evidence Before Attribution**
   - Never blame a module, service, or contributor solely on indirect signals or naming similarity.
   - Require direct, reproducible evidence before declaring a root cause or proposing a rule change.
5. **Respect Canonical Sources**
   - Canonical business rules live in [`business-rules/`](../../business-rules/README.md).
   - Database definitions live in [`.dbs/`](../../.dbs/README.md).
   - Requirements are indexed by [`modules.json`](../../../modules.json) under `.requirement-router/requirements/`.
   - Packs must link to canonical sources rather than duplicating their contents.
