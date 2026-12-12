# Investigation Report — `<Case Title>`

- **Date:** `<YYYY-MM-DD>`
- **Project:** `{{project_id}}`
- **Workflow:** `<workflow-name>`
- **Domains:** `<module-ids>`
- **Confidence:** `<High | Medium | Low | Insufficient Data>`

---

## 1. Executive Conclusion
State the confirmed finding (or current hypothesis and blocker) concisely.

## 2. Direct & Indirect Evidence
Separate **Observed Facts** (file:line, command output, SQL error), **Inferences**, and **Unverified Assumptions**.

## 3. Canonical Rules & Data Checks
- Business rules checked (`business-rules/rules/<module>/`)
- Database invariants / schemas checked (schemas, rules)

## 4. Scope & Unchecked Areas
List environments, branches, logs, or edge cases that could not be verified.

## 5. Recommended Next Actions
1. Targeted verification or regression test.
2. Follow-up requirement or Change Request (if a business rule needs updating).
