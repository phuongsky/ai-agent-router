# AI Requirement Router (`arr`)

> Capture software requirements, business rules, and code-flow analyses **once**, so every AI coding agent (Claude Code, Codex, Antigravity, Cursor, Gemini CLI) reuses them instead of re-reading the whole codebase — **fewer tokens, zero duplicate report files**.

IDE-agnostic · Local-first (no external LLM calls, no telemetry) · Git-first · JSON CLI + Agent Skills + optional MCP

[Quick Start](#quick-start) · [Core Commands](#core-commands) · [How It Works](#how-it-works) · [Security](#security) · [Documentation](#documentation) · [Contributing](#contributing)

---

## Quick Start

Requirements: Python 3.11+ or [`uv`](https://docs.astral.sh/uv/getting-started/installation/), Git. Works on Windows, macOS, and Linux.

```bash
# 1. Install the Skills for this project (add -g to install globally)
npx skills add phuongsky/ai-agent-router --skill requirement-router arr-investigation -y

# 2. Verify arr without cloning
uvx --from git+https://github.com/phuongsky/ai-agent-router arr --help

# 3. Register the project (auto-scans codebase and suggests business modules)
arr register . --json

# 4. Capture a requirement
arr save --module students --title "Add birth-date column" --type ui \
  --criteria "Column visible" --json

# 5. Upgrade an existing project later in one command (skills + CLI + governance + context)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr upgrade
```

> Prefix commands with `uvx --from git+https://github.com/phuongsky/ai-agent-router` if `arr` is not installed globally.  
> Every CLI command prints one JSON envelope: `{"success": true, "data": {...}, "error": null}` (or `exit 1` with `error.code` and `error.message`).

## Core Commands

| Group | Commands | Purpose |
| --- | --- | --- |
| Project | `register`, `list-projects`, `list-modules`, `scan`, `add-modules` | Register workspace, discover and maintain `modules.json` |
| Requirements | `classify`, `save`, `search`, `plan`, `index`, `export` | Classify, save (with duplicate guard), search, plan, bundle |
| Context Sync | `sync status`, `sync context` | Inspect Git state; discover or create `.agent/AGENTS.md`, `.claude/CLAUDE.md`, `.gemini/GEMINI.md` |
| Governance | `governance init`, `pack list/add`, `sync`, `validate`, `status` | Scaffold Business Rule Governance and packs (e.g. `investigation`) |
| Analysis Cache | `analysis find`, `check`, `save`, `list`, `index` | Keep **one canonical doc per subject** checked via Git blobs, file hashes, and URL TTL |
| Token (UTO) | `token estimate`, `optimize`, `search`, `memory`, `stats`, `inventory`, `audit`, `doctor` | Estimate tokens, trim noisy logs, redacted workspace search, local stats |
| Adapter | `adapter detect`, `generate`, `apply`, `rollback`, `status` | Configure IDE MCP servers safely (`--dry-run` preview, `--confirm` to write) |
| Upgrade | `upgrade` | One-command update: refresh skills, upgrade CLI, sync Governance & `.agent/.claude/.gemini` context |

Full flags and JSON schemas: [docs/cli-reference.md](docs/cli-reference.md) or `arr <command> --help`.

## How It Works

```text
Chat ─► AI Agent (semantic intent) ─► Skill / AGENTS.md ─► arr (JSON CLI or MCP)
                                                             │
                    ┌────────────────────────────────────────┴──────────────────┐
                    ▼ Share via Git (committed)                                 ▼ Local-only (git-ignored)
      .requirement-router/modules.json                              .requirement-router/new_modules.json, *.arr-tmp, *.lock
      .requirement-router/requirements/<module>/                    ~/.local/share/UTO (or %LOCALAPPDATA%\UTO on Windows)
      .requirement-router/governance/ (+ .doc/modules/ cache)
```

- **Agent handles semantics; `arr` enforces structure:** validates modules, prevents collisions/duplicates, and writes files atomically with inter-process file locks.
- **Reuse analyses first:** before reading source code to explain a flow or screen, agents call `arr analysis find`; fresh hits return the `## TL;DR` without re-reading files or spawning stray `report.md` files.
- **Zero-copy references:** code sources track Git blob IDs (`git diff` delta on changes), repo documents (`.docx`, `.pdf`, ...) track SHA-256 hashes in place, and web links track TTL (offline by default).
- **Short investigation trigger:** prompt `arr-investigation/ <question>` (or `/arr-investigation <question>`) to run read-only root-cause checks and auto-save into `.requirement-router/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`.

Workflow, discovery, and format details: [docs/concepts.md](docs/concepts.md).

## Example: Avoid Re-Analyzing Code

```bash
arr analysis find  --query "menu X display flow" --json        # fresh hit? -> use_cached
arr analysis check --subject menu-x-display-flow --json        # stale? -> update_incremental
arr analysis save  --module general --subject menu-x-display-flow --source src/... --body-file note.md --json
```

## Security

- **Local & offline by default:** no external LLM calls and no network access unless `--online` or `--fetch-urls` is explicitly passed to `arr analysis`.
- **Path & workspace boundaries:** rejects path traversal (`UNSAFE_PATH`); `arr token search` defaults to CWD + registered projects (use `UTO_WORKSPACES` to expand) and redacts likely secrets in snippets.
- **Safe IDE adapter mutations:** requires `--confirm`, creates `.uto-backup` backups, supports targeted `rollback`, and keeps an audit journal.
- Vulnerability reporting: see [SECURITY.md](SECURITY.md).

## Documentation

| Topic | File |
| --- | --- |
| Concepts, agent workflow & format | [docs/concepts.md](docs/concepts.md) |
| CLI reference | [docs/cli-reference.md](docs/cli-reference.md) |
| Governance packs & investigations | [docs/governance.md](docs/governance.md) |
| Analysis cache | [docs/analysis-cache.md](docs/analysis-cache.md) |
| Token optimizer (UTO) & storage paths | [docs/token-optimizer.md](docs/token-optimizer.md) |
| Step-by-step usage guide | [docs/usage.md](docs/usage.md) |
| IDE & MCP client adapters | [adapters/README.md](adapters/README.md) |
| Agent skill & full schemas | [skills/requirement-router/SKILL.md](skills/requirement-router/SKILL.md) |
| Changelog | [CHANGELOG.md](CHANGELOG.md) |

## Contributing

```bash
pip install -e ".[dev]"
pytest -q && ruff check . && mypy src
```

See [CONTRIBUTING.md](CONTRIBUTING.md). License: Apache-2.0.
