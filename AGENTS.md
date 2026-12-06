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
