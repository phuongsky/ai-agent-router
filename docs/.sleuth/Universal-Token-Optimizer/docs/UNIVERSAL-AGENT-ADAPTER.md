# UTO v1.2 — Universal Agent Adapter

## What it does
- Detects Antigravity, Claude Code, and Codex using PATH executables and known Windows user configuration paths.
- Generates one separate configuration artifact per IDE without touching existing IDE settings.
- Optional `apply` merges Antigravity JSON safely, uses the Claude CLI for user scope or `.mcp.json` for project scope, and uses the Codex CLI for its `config.toml`.
- Existing server names are never overwritten. JSON parse errors fail closed. Direct JSON writes create a `.uto-backup` backup and use atomic replacement.

## Detect

```powershell
.\scripts\uto-adapter.ps1 detect
```

Detection is heuristic: a known config directory or executable indicates presence, not proof that the IDE is currently running or signed in.

## Generate only (recommended first)

```powershell
.\scripts\uto-adapter.ps1 generate
```

Artifacts are written to `%LOCALAPPDATA%\UTO\generated-configs` by default:
- `antigravity.mcp_config.json`
- `claude.project.mcp.json`
- `codex.config.toml`

Generated files are examples/fragments. They do not overwrite or automatically replace original config files.

## Apply after reviewing

```powershell
# Apply only Antigravity
.\scripts\uto-adapter.ps1 apply -Agent antigravity -Confirm

# Apply Codex through `codex mcp add` (if CLI is installed)
.\scripts\uto-adapter.ps1 apply -Agent codex -Confirm

# Apply Claude Code as a project-scoped server in the selected workspace
.\scripts\uto-adapter.ps1 apply -Agent claude-code -Workspace 'D:\Work\MyRepo' -Confirm

# Apply all detected adapters (not recommended until each config is reviewed)
.\scripts\uto-adapter.ps1 apply -Confirm
```

Claude Code without `-Workspace` uses `claude mcp add --scope user` when the `claude` CLI is available. Claude project scope writes `.mcp.json` in the selected workspace; Claude may ask you to approve that project MCP. Codex uses `codex mcp add`. Both commands are delegated to the vendor CLI so its own config format and validation remain authoritative.

## Agent-specific configuration

### Antigravity
Global file: `%USERPROFILE%\.gemini\config\mcp_config.json`.
The adapter adds `mcpServers.uto` while preserving other top-level keys and servers. If `uto` already exists, it skips rather than replacing it. In the IDE, open Agent panel → `...` → MCP Servers → Manage MCP Servers → View raw config, then refresh/restart the server if needed.

### Claude Code
- User scope: managed through `claude mcp add --transport stdio --scope user uto -- <python> -m uto.server`.
- Project scope: `.mcp.json` at the selected workspace root. Review and approve the server in Claude Code.
- The adapter does not hand-edit `~/.claude.json`, because it is a CLI-managed file with per-project state.

### Codex
The adapter calls `codex mcp add uto -- <python> -m uto.server`. This writes the Codex MCP configuration in `~/.codex/config.toml` using the installed Codex CLI. The generated `codex.config.toml` is a standalone fragment for manual review if Codex CLI is not installed. The ChatGPT desktop app, Codex CLI, and IDE extension share the Codex host MCP configuration.

## Safety and limitations
- `apply` requires the explicit `-Confirm` switch.
- It does not edit unrelated servers or settings.
- It does not remove or rename any server.
- If `uto` already exists, it is left unchanged. Review and remove/rename it manually if you intend to replace it.
- Antigravity detection is based on executable/config paths; Antigravity IDE may be installed without a CLI executable.
- For a project config, do not commit machine-specific absolute Python paths unless the team standardizes that runtime path. User-scoped configuration is generally better for a per-machine local utility.
- MCP server registration does not guarantee connection success. Restart the host and verify all five UTO tools are listed.
