# MCP client adapters

MCP is optional: the `arr` CLI and the `requirement-router` Skill work without it. To expose the
tools over MCP, merge the `mcp.json.example` of your client into its MCP configuration
(keep existing servers, replace the absolute paths, then restart or reload the MCP host).
`arr adapter detect|generate|apply` can do this automatically for Antigravity, Claude Code and Codex.

| Client | Config location | Example file | Notes |
|---|---|---|---|
| Antigravity | its MCP server configuration | `antigravity/mcp.json.example` | Run `arr sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md` (updates existing `AGENTS.md` or creates `.agent/AGENTS.md`); install the Skill if Agent Skills are supported, otherwise put the workflow in project Rules. |
| Claude Code | `.mcp.json` at repo root | `claude-code/mcp.json.example` | Or `claude mcp add --transport stdio ai-requirement-router -- "<python>" -m requirement_router.server`. Context sync updates existing `CLAUDE.md` or creates `.claude/CLAUDE.md` with `@../.agent/AGENTS.md`. |
| Codex | `~/.codex/config.toml` | none (see below) | Context sync updates `AGENTS.md` (or creates `.agent/AGENTS.md`). Verify with `codex mcp list`. |
| Cursor | `.cursor/mcp.json` | `cursor/mcp.json.example` | Install the Skill, or paste its workflow into `.cursor/rules/requirement-router.mdc`. |
| Gemini CLI | per Gemini CLI MCP config | none | Same command and args as the generic setup; context sync updates `GEMINI.md` or creates `.gemini/GEMINI.md`. |
| VS Code / Copilot | `.vscode/mcp.json` | `vscode-copilot/mcp.json.example` | Enable the server in Copilot Agent mode; config keys vary by VS Code version. |
| Windsurf | Windsurf MCP configuration | `windsurf/mcp.json.example` | Copy the workflow from `AGENTS.md` into workspace Rules if it is not loaded automatically. |
| Any MCP client | stdio server | none | Command: your Python with `-m requirement_router.server` (or `arr-mcp`). |

Codex `config.toml` example:

```toml
[mcp_servers.ai-requirement-router]
command = "C:\\PATH\\TO\\PYTHON.EXE"
args = ["-m", "requirement_router.server"]
```

Generic checklist: expose the 13 tools (`arr_list_projects`, `arr_list_modules`, `arr_classify`,
`arr_save`, `arr_search`, `arr_analysis_find`, `arr_analysis_check`, `arr_analysis_save`,
`uto_estimate_tokens`, `uto_optimize_output`, `uto_search_context`, `uto_get_memory`,
`uto_get_stats`), add `.agent/AGENTS.md` (or `AGENTS.md`) or the Skill to the agent's context,
and ensure the workflow follows: resolve project, classify, validate, save, report.
