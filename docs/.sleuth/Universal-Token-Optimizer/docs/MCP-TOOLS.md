# UTO v1.1 MCP tools

| Tool | Inputs | Behavior |
|---|---|---|
| `uto_estimate_tokens` | `text` OR `file_path` | Approximate count using ceil(chars/4). |
| `uto_optimize_output` | `output`, optional `project` | Collapses duplicate/progress lines; preserves critical lines; fail-safe returns original. |
| `uto_search_context` | `workspace`, `query`, optional limits/globs | Read-only lexical search; respects workspace allow-list. |
| `uto_get_memory` | `project`, `scope`, `query`, `limit` | Reads local JSONL project/session memory. |
| `uto_get_stats` | `days`, optional `project` | Local SQLite usage/savings estimates. |

## Install

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\scripts\install-v11.ps1              # dry run
.\scripts\install-v11.ps1 -Apply     # install
.\scripts\test-v11.ps1
```

## MCP registration

The exact config location/schema varies by host and version. Use this command in the host's documented MCP server configuration:

- Command: `python`
- Arguments: `-m`, `uto.server`
- Command: absolute path to `.venv\Scripts\python.exe` from the UTO install directory
- Environment: `UTO_WORKSPACES` = semicolon-separated Windows paths, e.g. `D:\Work;D:\Hero Chinese Dev`

Example JSON is in `config/mcp.example.json`. Do not overwrite an existing MCP configuration; merge only the `uto` server entry after making a backup. Restart the IDE and verify all five tools appear.
