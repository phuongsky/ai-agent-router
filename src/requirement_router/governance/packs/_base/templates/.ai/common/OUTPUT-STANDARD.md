# Output Standard

All structured pack reports (such as `.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`) must follow a consistent, auditable structure.

## Required Report Sections

1. **Executive Conclusion** — Concise summary of the confirmed finding or status.
2. **Confidence Level** — One of `High`, `Medium`, `Low`, or `Insufficient Data` per [`CONFIDENCE-LEVELS.md`](CONFIDENCE-LEVELS.md).
3. **Direct & Indirect Evidence** — Citations with file paths, symbols, commands, and timestamps per [`EVIDENCE-STANDARD.md`](EVIDENCE-STANDARD.md), separating facts from inferences.
4. **Scope & Unchecked Areas** — Explicitly state what was **not** checked, environments not tested, or access limitations.
5. **Recommended Next Actions** — Concrete, minimal next steps (e.g., regression tests, business-rule review, targeted fix).

## Formatting Rules

- Write clearly in plain UTF-8 Markdown.
- Keep paths relative to the repository root.
- Preserve exact error messages and stack traces; never paraphrase away critical diagnostic details.
