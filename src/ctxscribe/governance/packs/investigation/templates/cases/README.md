# Investigation Cases

This directory (`cases/`) is the **only writable output location** for the `.investigation` pack.

Create one subfolder per case using `<YYYY-MM-DD>-<slug>/`:
- `report.md` — Structured report following [`../.templates/investigation-report.md`](../.templates/investigation-report.md) and [`../../.ai/common/OUTPUT-STANDARD.md`](../../.ai/common/OUTPUT-STANDARD.md).
- `evidence.md` — Optional sanitized trace log (no PII, passwords, keys, or raw production dumps).
