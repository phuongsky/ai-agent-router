# Universal Token Optimizer v1.2

Local-first MCP server and Universal Agent Adapter for Antigravity, Claude Code, Codex, and other MCP-compatible agents. Windows native, no Docker, no model gateway.

## Five MCP tools
1. `uto_estimate_tokens` — approximate token estimation.
2. `uto_optimize_output` — safe log/terminal reduction with critical-line preservation and fail-safe fallback.
3. `uto_search_context` — read-only lexical code search in an explicitly supplied workspace.
4. `uto_get_memory` — retrieve local project/session JSONL memory.
5. `uto_get_stats` — local SQLite usage and estimated savings.

## v1.2 Universal Agent Adapter

Detect installed agent CLIs/config locations, generate per-IDE MCP configuration artifacts, and optionally apply safely:

```powershell
# Detect Antigravity, Claude Code, Codex
.\scripts\uto-adapter.ps1 detect

# Generate separate config files; does not edit IDE settings
.\scripts\uto-adapter.ps1 generate

# Review generated files under %LOCALAPPDATA%\UTO\generated-configs

# Apply only after review; explicit confirmation required
.\scripts\uto-adapter.ps1 apply -Agent antigravity -Confirm
.\scripts\uto-adapter.ps1 apply -Agent codex -Confirm
.\scripts\uto-adapter.ps1 apply -Agent claude-code -Workspace 'D:\Work\MyRepo' -Confirm
```

The adapter preserves existing MCP entries. It skips an existing server named `uto`, backs up JSON files before direct writes, uses the Claude/Codex vendor CLIs where appropriate, and never hand-edits Claude's `~/.claude.json`. See `docs/UNIVERSAL-AGENT-ADAPTER.md`.

## Install

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\scripts\install-v11.ps1
.\scripts\install-v11.ps1 -Apply
.\scripts\test-v11.ps1
```

Python 3.10+. Dependencies install from `requirements.txt` / `pyproject.toml`.

## Run MCP server

```powershell
C:\Tools\Universal-Token-Optimizer-v1.1\.venv\Scripts\python.exe -m uto.server
```

Set `UTO_WORKSPACES` to restrict searchable roots, e.g. `$env:UTO_WORKSPACES='D:\Work;D:\Hero Chinese Dev'`. Without this variable, the caller-supplied workspace must still exist; for stricter deployments, set the allow-list.

See `docs/MCP-TOOLS.md`, `docs/SAFETY.md`, `docs/UNIVERSAL-AGENT-ADAPTER.md`, and `config/mcp.example.json`. MCP host configuration is intentionally manual to avoid overwriting existing Antigravity/Claude/Codex settings.

Token counts use `ceil(characters/4)` and are only estimates.
