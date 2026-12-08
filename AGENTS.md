# AI Requirement Router — portable agent instructions

For any new or changed software requirement, use the `requirement-router` Agent Skill
to execute the `arr` JSON CLI (`uvx --from git+https://github.com/phuongsky/ai-agent-router arr <command> --json`,
or `arr` directly if installed) — or use the `ai-requirement-router` MCP tools if configured.

Autonomous Chat Capture Rule (CRITICAL — ZERO-PROMPT AUTO-SAVE):
- When the user discusses, mentions, outlines, or requests any software requirement, feature, UI update, business rule, or bug fix during chat:
  - IMMEDIATELY and AUTONOMOUSLY execute `arr save` to record it into the corresponding module requirement file.
  - DO NOT stop to ask permission (NEVER ask "Should I run `arr save --module <mod> --title ...`?").
  - DO NOT output the `arr save` command waiting for user approval. Execute it directly, confirm `data.status == "saved"`, and report the requirement ID and destination file path.
  - Consult `.requirement-router/requirements/_routing-rules.md` (and `_index.md`) for routing dictionary and module keywords if available.
  - Only ask clarifying questions if `arr classify` returns `status == "needs_clarification"` or confidence is low (< 70%).

Analysis Cache Rule (CRITICAL — LOOKUP BEFORE ANALYZE):
- Before analyzing how existing code, a screen/menu, a flow or a module works, run `arr analysis find --query "<keywords>"` and follow its `decision`:
  - `use_cached`: answer from the hit's `tldr`; open the saved file only for details. Do NOT re-read the source code and do NOT create a new report file.
  - `update_incremental`: re-read ONLY `stale_sources` (use `delta.diff_cmd` for code), edit the saved file, then `arr analysis save --base-version <version>`.
  - `analyze_new`: analyze, then persist ONE file with `arr analysis save --module <mod> --subject <slug> --source <file|url> ... --body-file <md>` (the body needs a `## TL;DR` section of at most 40 lines).
- NEVER write `report.md`, `analysis.md` or similar into the working directory; one canonical file per subject lives under `.requirement-router/governance/.doc/modules/<module>/`.
- List every file the analysis relied on with `--source`: code files, documents kept in the repo (`.docx`, `.pdf`, `.xlsx`, ...) and web links (`https://...`). Do not copy those documents into `.doc/`; they are referenced and hash-checked in place.
- Saving re-baselines all sources: only save after accounting for every `stale_sources` entry.
- Web links are only verified offline (TTL) unless the user explicitly allows `arr analysis check --online`.

Required sequence:
1. Resolve the active registered project (`arr list-modules --json`, or bootstrap an unregistered workspace with `arr register . --json`, which automatically scans the codebase, registers discovered modules, and suggests initializing Business Rule Governance via `arr governance init`); check `arr list-projects --json` and ask if ambiguous.
2. Inspect its module registry (`arr list-modules --json`) and search existing requirements (`arr search --query "..." --json`) to check for duplicates.
3. Semantically select one primary module and optional related modules from registered module IDs. Refer to `.requirement-router/requirements/_routing-rules.md` if available.
4. Validate classification (`arr classify --request "..." --module ... --type ... --json`, or `arr_classify`); if `status` is `needs_clarification`, ask the user instead of saving.
5. Save immediately after successful classification (`arr save ... --json`, or `arr_save`) and confirm `data.status == "saved"`.
6. Report the generated requirement ID, project, module(s), destination file path, and analysis plan path.
7. Do not implement unless the user explicitly asks.

Safety boundaries:
- Do not capture ordinary questions, explanations, or general conversation.
- Do not guess or invent business rules, requirements, or acceptance criteria.
- Do not overwrite an existing `.requirement-router/modules.json` or delete existing requirements.
- Do not automatically commit, push, or delete Git changes.
- Saving requirements does not grant permission to modify application source code.
- Universal Token Optimizer (UTO): you may use `arr token` (`arr uto`) or `uto_*` MCP tools for local token estimation, safe log reduction, lexical context search, memory lookup, and workspace audits, while never truncating protected business rules, `.resx`, `AGENTS.md`, or error/SQL stack traces.
- Universal Agent Adapter: `arr adapter detect / generate / status` are read-only or artifact-only; `arr adapter apply` requires explicit user approval (`--confirm`) and never overwrites existing MCP servers.
- Governance Packs: `arr governance init / pack add / sync` (without `--force`) preserve user-edited `seed` files; passing `--force` requires explicit user approval. When governance packs exist, follow the progressive load order starting at `.requirement-router/governance/AGENTS.md`.
- Investigation Shorthand (`arr-investigation/ ...` or `/arr-investigation ...`): Use the `arr-investigation` skill (and `.requirement-router/governance/.investigation/AGENTS.md`) in read-only mode, auto-saving reports to `.requirement-router/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md` without triggering `arr save`.
