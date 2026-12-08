# AI Requirement Router — Community Edition

**IDE-agnostic · Multi-project · Agent-Skill-native · Git-first · Local-first**

---

### ⚡ Quick Start Commands

Run directly via `uvx` in any project workspace (no repository cloning or environment setup required):

```bash
# 1. Register current project (auto-scans codebase and discovers modules into modules.json)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr register .

# 2. View registered modules in current project
uvx --from git+https://github.com/phuongsky/ai-agent-router arr list-modules

# 3. Search saved requirements across all modules
uvx --from git+https://github.com/phuongsky/ai-agent-router arr search --query "students"

# 4. Manually save a requirement
uvx --from git+https://github.com/phuongsky/ai-agent-router arr save --module students --title "Add birth date" --criteria "Display birth date dd/mm/yyyy" --criteria "Allow filtering by birth year"

# 5. Scan codebase structure to discover modules (saved to .requirement-router/new_modules.json)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr scan

# 6. Register additional modules into configuration (auto-reads .requirement-router/new_modules.json, add --dry-run to preview)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr add-modules

# 7. Check Git sharing status and detect duplicate IDs across branches
uvx --from git+https://github.com/phuongsky/ai-agent-router arr sync status

# 8. Sync module index into AI agent contexts (AGENTS.md / CLAUDE.md / GEMINI.md)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr sync context

# 9. Export all requirements into a consolidated bundle for stakeholders or cloud upload
uvx --from git+https://github.com/phuongsky/ai-agent-router arr export --bundle

# 10. Generate or refresh module requirement analysis & implementation plans
uvx --from git+https://github.com/phuongsky/ai-agent-router arr plan --module students
# Or refresh plans for all modules across the project:
uvx --from git+https://github.com/phuongsky/ai-agent-router arr plan --all

# 11. Initialize Business Rule Governance (BRG) & shared base pack in .requirement-router/governance
uvx --from git+https://github.com/phuongsky/ai-agent-router arr governance init
# Install modular Investigation Pack (per-module domains + 5 investigation capabilities):
uvx --from git+https://github.com/phuongsky/ai-agent-router arr governance pack add investigation
# Sync missing domains after modules.json updates, validate links/frontmatter, or inspect status:
uvx --from git+https://github.com/phuongsky/ai-agent-router arr governance sync
uvx --from git+https://github.com/phuongsky/ai-agent-router arr governance validate
uvx --from git+https://github.com/phuongsky/ai-agent-router arr governance status

# 12. Universal Token Optimizer (UTO) — estimate, optimize logs, search, inventory, audit, stats, doctor
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token estimate README.md
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token inventory --top 30
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token audit
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token doctor

# 13. Universal Agent Adapter (UTO v1.2) — detect IDEs & generate/apply MCP configs safely
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter detect
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter generate
```

---

AI Requirement Router captures natural-language software requirements, classifies them
into registered business modules, checks duplicates, and appends structured Markdown
requirements. It works out of the box with any Agent Skills-compatible coding assistant
via the `requirement-router` skill and the `arr` JSON CLI (run with `uvx` without cloning),
and also supports optional MCP stdio integration.

- No Docker
- No database server
- No hosted API required by the router
- No source-code modification
- No automatic Git commit/push
- Markdown files remain in your own repository

## Architecture

```text
User chat
   |
   v
IDE / Coding Agent (semantic understanding)
   |  Agent Skill (SKILL.md) + AGENTS.md
   v
arr JSON CLI (via uvx or local install)   [or Optional MCP stdio server]
   |
   v
Python Router Core
   |-- project registry (outside repositories)
   |-- module registry (.requirement-router/modules.json)
   |-- rule validation + confidence gate
   |-- duplicate fingerprint
   |-- safe relative-path validation
   v
.requirement-router/requirements/<module>/*.md
   |
   v
Git ignored (.requirement-router/ added to .gitignore)
```

**Important:** Agent Skills (`SKILL.md`) provides the portable instruction workflow and
drives the `arr` JSON CLI (with MCP stdio available as an optional transport). The
model/IDE performs semantic understanding; the Python router validates the selected module
against the project's registered module list and local aliases. It never calls an external
LLM or sends project data over the network.

## Requirements

- Windows 11, macOS, or Linux
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/) (recommended for zero-clone `uvx` execution) and/or Python 3.11+
- Node.js / `npx` (for installing the universal Agent Skill via `npx skills add`)
- Git (recommended)
- An Agent Skills-compatible or MCP-compatible coding assistant

## Quick Start (Universal Agent Skill + `uvx`)

### 1. Install the Universal Agent Skill

**Option A: Install for the current project only (Local, recommended for project repos):**
Run inside your project directory (e.g., `E:\Web\HAM>`):
```bash
npx skills add phuongsky/ai-agent-router --skill requirement-router arr-investigation -y
```
*(Installs directly to `<your-project>/.agents/skills/`)*

**Option B: Install globally for all projects on your machine (Global):**
```bash
npx skills add phuongsky/ai-agent-router --skill requirement-router arr-investigation -g -y
```
*(Installs to `~/.agents/skills/`)*

*(Note: The `-y` flag skips interactive confirmation prompts.)*

### 2. Verify the No-Clone `uvx` Runtime

Run `arr` directly from GitHub without cloning the repository or creating a virtualenv:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr --help
```

### 3. Auto-Bootstrap Project Registration (Auto-Scan & Module Discovery)

From the root of any project repository, run:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr register .
```

This single command registers the project in your local registry, automatically scans
the project codebase (`arr scan`), discovers business modules (from models, controllers,
features), generates `.requirement-router/new_modules.json`, and appends them directly into
`.requirement-router/modules.json` (`arr add-modules`) all at once! (Existing custom modules
are never overwritten). Use `--no-scan` if you wish to register without automatic scanning.

You can also register multiple projects with explicit IDs and paths:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr register --id demo-crm --name "Demo CRM" --path "/path/to/demo-crm"
uvx --from git+https://github.com/phuongsky/ai-agent-router arr list-projects
```

Registry location:
- Windows: `%LOCALAPPDATA%\AIRequirementRouter\projects.json` (unless `ARR_HOME` is set)
- macOS/Linux: set `ARR_HOME` to choose a custom directory (defaults to `~/AppData/Local/AIRequirementRouter/projects.json` when `LOCALAPPDATA` is unset)

Edit `.requirement-router/modules.json` in each project to customize business modules,
aliases, and target Markdown paths. See `examples/modules.json`.

### 4. Optional Portable Instructions

Copy `AGENTS.md` into your project root if your coding assistant reads `AGENTS.md`.

## JSON CLI Commands

All `arr` subcommands emit a single JSON envelope on `stdout` (`--json` is accepted before
or after subcommands and JSON output is always enabled):

- Success (`exit 0`): `{"success": true, "data": {...}, "error": null}`
- Failure (`exit 1`): `{"success": false, "data": null, "error": {"code": "...", "message": "..."}}`

Prefix commands below with `uvx --from git+https://github.com/phuongsky/ai-agent-router `
when running without a local install.

| Command | Alias | Purpose | Example |
| --- | --- | --- | --- |
| `register` | — | Register a local project and initialize `.requirement-router/modules.json` if missing | `arr register . --json` |
| `list-projects` | `list` | List all registered projects and directory availability | `arr list-projects --json` |
| `list-modules` | `modules` | List modules, target files, and aliases (auto-resolves project from CWD unless `--project` is passed) | `arr list-modules --json` |
| `scan` | — | Read-only scan of workspace structure to help infer business modules | `arr scan --json` |
| `add-modules` | — | Append-only batch registration of new modules into `modules.json` | `arr add-modules --modules-file new_modules.json --json` |
| `classify` | — | Validate semantic `--module` and `--type` against registered modules and local rules | `arr classify --request "Add birth-date column" --module students --type ui --json` |
| `save` | — | Validate classification, check duplicates, and atomically append Markdown requirement | `arr save --module students --title "Add birth-date column" --type ui --criteria "Column visible" --json` |
| `search` | — | Diacritic- and case-insensitive search across saved project requirement files | `arr search --query "birth-date" --limit 20 --json` |
| `sync status` | — | Inspect Git sharing state, uncommitted files, and duplicate requirement IDs | `arr sync status --json` |
| `sync context` | — | Find & update context files across codebase or create in `.agent/` / `.claude/` / `.gemini/` | `arr sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md --json` |
| `export` | — | Consolidate all module requirements into a single Markdown bundle for cloud/docs | `arr export --bundle --json` |
| `governance` | — | Manage Business Rule Governance & modular Governance Packs (`init`, `pack list/add`, `sync`, `validate`, `status`) | `arr governance pack add investigation --json` |
| `analysis` | — | Analysis cache: `find` an existing analysis before analyzing, `check` freshness (Git/doc hashes, link TTL), `save` ONE canonical file per subject | `arr analysis find --query "menu X display flow" --json` |
| `token` | `uto` | Universal Token Optimizer (`estimate`, `optimize`, `search`, `memory`, `stats`, `inventory`, `audit`, `doctor`) | `arr token doctor --json` |
| `adapter` | — | Universal Agent Adapter (`detect`, `generate`, `apply --dry-run/--confirm`, `rollback`, `status`) | `arr adapter detect --json` |

### Command Options

- **`arr register [path] [--path PATH] [--id ID] [--name NAME] [--no-scan] [--json]`**
  Registers `path` (default `.`) in `projects.json`, creates `.requirement-router/modules.json` if absent, and automatically scans codebase and registers discovered modules.
- **`arr list-projects [--json]`**
  Lists all registered projects (`id`, `name`, `root`, `enabled`, `exists`) and registry path.
- **`arr list-modules [--project PROJECT_ID] [--json]`**
  Lists configured modules for the current workspace project or `--project`.
- **`arr scan [--project PROJECT_ID] [--max-depth N] [--max-entries N] [--json]`**
  Scans workspace structure (manifests, candidate folders, routes, models, docs) respecting `.gitignore` and skipping secrets.
- **`arr add-modules [PATH] [--modules-file PATH] [--project PROJECT_ID] [--dry-run] [--json]`**
  Validates and appends new modules to `.requirement-router/modules.json`. Rejects alias collisions and skips existing IDs without modifying registered modules.
- **`arr classify --request TEXT [--project PROJECT_ID] [--module MODULE] [--type TYPE] [--json]`**
  Validates `--module` against the project's module registry and keyword evidence (`--text` is an alias for `--request`). Returns `status: "classified"` or `status: "needs_clarification"`.
- **`arr save --module MODULE --title TITLE [--request TEXT] [--description DESC] [--type TYPE] [--criteria CRITERIA ...] [--related RELATED ...] [--project PROJECT_ID] [--json]`**
  Repeatable `--criteria` and `--related` flags are recommended across PowerShell, CMD, and POSIX shells (JSON arrays and semicolon-separated strings are also supported; `--criteria` preserves natural commas, while `--related` also accepts comma-separated IDs). Returns `status: "saved"`, `"duplicate"`, `"possible_duplicate"`, or `"needs_clarification"`.
- **`arr search --query QUERY [--project PROJECT_ID] [--limit LIMIT] [--json]`**
  Searches all configured module Markdown files (clamped `--limit` `1..100`, default `20`).
- **`arr sync status [--project PROJECT_ID] [--json]`**
  Reports Git tracking status of requirements files, duplicate sequence IDs between branches, and agent context block freshness.
- **`arr sync context [--project PROJECT_ID] [--targets TARGETS] [--inline] [--dry-run] [--json]`**
  Scans the project codebase to update matching `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, etc. in place, or creates missing targets inside hidden folders (`.agent/AGENTS.md`, `.claude/CLAUDE.md`, `.gemini/GEMINI.md`, `.<name>/<FILE>.md`) with a relative `@...` import (`@../.agent/AGENTS.md` or `@../AGENTS.md`) bounded by `<!-- arr:begin v1 --> ... <!-- arr:end -->`.
- **`arr export [--project PROJECT_ID] [--bundle] [--output PATH] [--dry-run] [--json]`**
  Consolidates all module requirements into `.requirement-router/export/requirements-bundle.md` (or custom `--output`).
- **`arr governance (init|pack list|pack add|sync|validate|status) [options] [--json]`**
  Scaffolds BRG + `_base` pack (`init --dry-run`), installs optional packs (`pack add investigation`), regenerates domain profiles/manifests (`sync`), and runs cross-platform Python validation (`validate`). With the `arr-investigation` skill installed (or after `arr sync context`), you can prompt concisely with `arr-investigation/ <question>` or `/arr-investigation <question>` and reports auto-save to `.requirement-router/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`. See `skills/requirement-router/references/governance-packs.md`.
- **`arr token <subcommand> [options] [--json]`** (alias **`arr uto`**)
  Runs Universal Token Optimizer subcommands: `estimate`, `optimize`, `search`, `memory`, `stats`, `inventory`, `audit`, `doctor`. See `skills/requirement-router/references/token-optimizer.md` and `cli-reference.md`.
- **`arr adapter (detect|generate|apply|rollback|status) [options] [--json]`**
  Detects Antigravity, Claude Code, and Codex, generates separate MCP config fragments, simulates (`--dry-run`) or safely merges configs (`--confirm`, checking `<cli> mcp get` before `mcp add`), and rolls back only UTO-managed changes (`rollback --confirm`).

For complete payload schemas and error codes (`PROJECT_UNRESOLVED`, `PROJECT_NOT_FOUND`,
`INVALID_ARGUMENT`, `UNSAFE_PATH`, `INVALID_CONFIGURATION`, `ROUTER_ERROR`), see
`skills/requirement-router/references/cli-reference.md`.

## Example Agent Workflow

User:
> Student roster: please add a birth date column and allow filtering by branch.

Agent:
1. Resolve current workspace and read modules:
   `arr list-modules --json` (or `arr register . --json` if unregistered).
2. Search for duplicates:
   `arr search --query "birth date" --json`.
3. Semantically choose `students` as primary module.
4. Validate classification:
   `arr classify --request "Student roster: please add a birth date column and allow filtering by branch." --module students --type ui --json`.
5. If `data.status == "classified"`, run `arr save` with a concise `--title`, faithful
   `--description`, testable `--criteria`, and optional `--related` modules.
6. Report `REQ-STU-0001` and the target Markdown file path (`data.file`).

A request "add teacher-in-charge column to student list" remains primarily `students`;
`teachers` can be included via `--related teachers`.

## Codebase Scanning & Automatic Module Discovery

When working in an existing codebase, the `requirement-router` skill can discover business modules automatically instead of requiring you to write `.requirement-router/modules.json` by hand:

1. **Scan workspace**: `arr scan --json` inspects manifests (`package.json`, `pyproject.toml`, etc.), candidate directories (`src/features/*`, `app/*`, `controllers`, `models`, `routes`), and documentation, while strictly ignoring secret files (`.env*`, keys, tokens) and build outputs.
2. **Propose modules**: The agent groups discovered features into 5–15 business areas (Orders, Reports, Calendar, etc.) with relevant multilingual aliases.
3. **Register modules atomically**: `arr add-modules --modules-file <file> --json` validates schema and alias uniqueness, skipping existing IDs and preventing collisions without modifying registered modules. All requirements are configured to reside safely inside `.requirement-router/requirements/<id>/`.

See `skills/requirement-router/references/module-discovery.md` for full discovery heuristics.

## Classification and Confidence

The AI agent provides semantic module selection. The router verifies:
- the module exists in the project's module registry
- destination path is relative and stays inside the project root
- deterministic aliases/rules do not strongly contradict the selection
- confidence/ambiguity gates (`MIN_RULE_CONFIDENCE = 0.45`)

The router never trusts an arbitrary filesystem path from the agent.

## Requirement Format

Each saved item includes:
- unique module-scoped ID (e.g., `REQ-STU-0001`)
- timestamp
- project, module, type, status
- related modules
- description
- acceptance criteria
- original user request
- duplicate fingerprint marker

Files are append-only. For changes to an existing requirement, add a follow-up requirement
that references the previous ID.

## Universal Token Optimizer (UTO)

AI Requirement Router includes a local-first, Windows-native **Universal Token Optimizer (UTO)** layer modeled after UTO v1.0 + v1.1 + v1.2 (`arr token` / `arr uto`, `arr adapter`, `.\scripts\uto-adapter.ps1`, and MCP tools `uto_*`):

- **Safe Log & Terminal Compression**: Collapses repetitive info/progress output while strictly preserving all errors, warnings, SQL exceptions, stack traces, and failing test assertions (with automatic fail-safe fallback).
- **Protected-File & Secret Safeguards**: Audits and preserves `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `*.resx`, Business Rules, and requirements; automatically skips `.env*`, keys, credentials, build artifacts, and binary files.
- **Local Memory & Analytics**: Reads project/session JSONL memory from `%LOCALAPPDATA%\UTO\data\memory` (`UTO_DATA_DIR` override) and logs heuristic `chars/4` token savings to `%LOCALAPPDATA%\UTO\data\uto_stats.sqlite3`.
- **Companion-Friendly**: Works cleanly alongside optional local CLI companions such as `rtk` (`rtk-ai/rtk`), `repomix` (`yamadashy/repomix`), and `TokenEconomizer` (`microsoft/TokenEconomizer`), inspected via `arr token doctor`.

### End-to-End UTO Deployment & Usage Commands

Run the complete workflow from start to finish (replace `uvx --from git+https://github.com/phuongsky/ai-agent-router arr` with `arr` if installed locally):

```powershell
# ==============================================================================
# PHASE 1: Environment & Diagnostics (UTO v1.0)
# ==============================================================================
# 1. Check Python, SQLite, MCP SDK, UTO storage paths, and companion tools (rtk, repomix, git, node, uv)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token doctor --workspace . --json

# 2. Audit protected files (Business Rules, .resx, AGENTS.md, requirements) and likely secrets (paths only)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token audit --workspace . --json

# 3. Rank the largest token-consuming files in the workspace against budget thresholds (warning >= 4000, critical >= 12000)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token inventory --workspace . --top 30 --json

# 4. Estimate tokens for a specific file or inline text (ceil(characters / 4) heuristic)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token estimate README.md --json
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token estimate --text "public class StudentService {}" --json

# ==============================================================================
# PHASE 2: Daily Token Optimization, Context Search, Memory & Stats (UTO v1.1)
# ==============================================================================
# 5. Compress noisy build/test/terminal logs while preserving all errors, SQL exceptions, and stack traces
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token optimize --file build.log --project demo-crm --json

# 6. Perform read-only lexical code search with +/-3 line snippets (respects UTO_WORKSPACES if set)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token search --query "StudentService" --workspace . --max-results 8 --json

# 7. Query local JSONL project/session memory (%LOCALAPPDATA%\UTO\data\memory\<project>.jsonl)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token memory --project demo-crm --scope all --query "architecture" --json

# 8. View local SQLite token usage and estimated savings over the last 30 days
uvx --from git+https://github.com/phuongsky/ai-agent-router arr token stats --days 30 --json

# 9. (Optional) Start the local MCP stdio server exposing all 5 uto_* and 8 arr_* tools
uvx --from git+https://github.com/phuongsky/ai-agent-router arr-mcp

# ==============================================================================
# PHASE 3: Universal Agent Adapter — Multi-IDE MCP Setup (UTO v1.2 / v1.3)
# ==============================================================================
# 10. Detect installed Agent IDEs/CLIs (Antigravity, Claude Code, Codex)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter detect --json
# Or using the local Windows PowerShell wrapper:
.\scripts\uto-adapter.ps1 detect

# 11. Generate isolated per-IDE config fragments in %LOCALAPPDATA%\UTO\generated-configs\ (does NOT edit IDE files)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter generate --uvx --json
# Or via PowerShell wrapper:
.\scripts\uto-adapter.ps1 generate

# 12. Preview apply changes without writing any IDE config (--dry-run / -DryRun)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter apply --uvx --dry-run --json
.\scripts\uto-adapter.ps1 apply -DryRun

# 13. Apply MCP config ONLY after review (explicit --confirm / -Confirm required; verifies mcp get before mcp add)
#     - Antigravity (~/.gemini/config/mcp_config.json with .uto-backup):
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter apply --agent antigravity --uvx --confirm --json
#     - Claude Code (project scope .mcp.json):
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter apply --agent claude-code --workspace . --uvx --confirm --json
#     - Claude Code (user scope via `claude mcp get` + `claude mcp add`, never hand-edits ~/.claude.json):
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter apply --agent claude-code --uvx --confirm --json
#     - Codex (via `codex mcp get` + `codex mcp add`):
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter apply --agent codex --uvx --confirm --json
#     (Or using .\scripts\uto-adapter.ps1 apply -Agent <antigravity|claude-code|codex> [-Workspace 'D:\Work\MyRepo'] -Confirm)

# 14. Verify final adapter status, history journal, and resolved MCP runtime
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter status --json

# 15. (Optional) Preview or safely roll back ONLY UTO-managed changes (preserves newer user MCP servers)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter rollback --dry-run --json
uvx --from git+https://github.com/phuongsky/ai-agent-router arr adapter rollback --confirm --json
.\scripts\uto-adapter.ps1 rollback -Confirm
```

- **Artifacts generated**: `antigravity.mcp_config.json`, `claude.project.mcp.json`, and validated `codex.config.toml`.
- **Non-destructive protection**: Pre-checks `claude mcp get` / `codex mcp get` (fails closed on unknown state, skips if `uto` already exists); never removes existing MCP servers; creates `.uto-backup` backups and uses atomic writes on JSON updates; fails closed on malformed JSON; records an audit journal (`adapter-history.jsonl`) so `rollback` only reverts UTO-managed entries and preserves any servers added later.

## Optional MCP Integration

If your IDE or agent prefers MCP stdio tools instead of shell CLI execution, the package
also ships an MCP stdio server (`arr-mcp` / `uto-mcp` / `requirement_router.server`).

Run directly via `uvx`:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr-mcp
```

Or configure an MCP host using a local virtual environment:
- command: absolute path to the project's virtual-environment Python executable
- args: `["-m", "requirement_router.server"]`
- env (optional): `{"UTO_WORKSPACES": "D:\\Work;D:\\Projects"}` to restrict UTO workspace access

The project pins the maintained MCP Python SDK v1 API line (`mcp>=1.28,<2`) to avoid
breaking v2 SDK API changes; the MCP wire protocol remains standard across compatible
clients.

The examples in `adapters/` are starting points. Merge the entry into your IDE's existing
MCP configuration without overwriting unrelated servers, then restart/reload the MCP host.

Available MCP tools:
- Router tools: `arr_list_projects`, `arr_list_modules`, `arr_classify`, `arr_save`, `arr_search`
- Analysis cache tools: `arr_analysis_find`, `arr_analysis_check`, `arr_analysis_save`
- UTO v1.1 tools: `uto_estimate_tokens`, `uto_optimize_output`, `uto_search_context`, `uto_get_memory`, `uto_get_stats`

## Git Workflow

```bash
git add .requirement-router/modules.json requirements AGENTS.md
git commit -m "docs(requirements): capture new requirements"
```

The router never commits or pushes automatically.

## Install from Source & Development

For contributors or users who prefer a local editable installation:

```bash
git clone https://github.com/phuongsky/ai-agent-router
cd ai-agent-router
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

macOS/Linux:

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Run tests and linter:

```bash
python -m unittest discover tests
pytest
ruff check .
```

## Security Model

- Local-only file operations
- Registered projects only
- Module destinations must be relative to project root
- Path traversal is rejected
- Writes are atomic
- No auto commit/push/delete
- No telemetry
- Review MCP configuration before enabling write-capable tools in an IDE

## Compatibility

- **Agent Skills clients:** Install globally with `npx skills add phuongsky/ai-agent-router --skill requirement-router -g -y` or copy `skills/requirement-router/`.
- **CLI / `uvx` workflows:** Invoke `arr` directly via `uvx` or local install with structured JSON output.
- **MCP clients:** Connect to `arr-mcp` or `python -m requirement_router.server`; see `adapters/` for client-specific examples.

## How to Use the requirement-router Skill

Using the `requirement-router` skill is simple and fully automated. You do not need to memorize complex CLI commands, as your AI Agent runs the underlying shell operations automatically.

Here is a guide ranging from primary usage to advanced scenarios:

### 1. Primary Workflow: Natural Chat with Your Agent in Your IDE (Recommended)

In any Agent-enabled IDE (Antigravity, Cursor, Claude Code, Windsurf, etc.), simply open your project and ask the agent to record a feature, bug report, or business change:

**Example prompts you can send to your Agent:**

> "Record requirement: Add a birth date column to the student list, allowing filtering and sorting by birth date."

or:

> "Create a new requirement: When generating a tuition invoice, the system must automatically send a notification to parents via email or SMS."

or:

> "Check if this project already has any requirements related to 'student birth date'."

### 2. What the Agent Does Behind the Scenes

As soon as you give the prompt, the Agent reads instructions from `SKILL.md` and executes the standard workflow:

```mermaid
flowchart TD
    A["1. You prompt the requirement"] --> B["2. Agent verifies / auto-registers: arr register"]
    B --> C["3. Agent reads module list: arr list-modules"]
    C --> D["4. Agent checks for duplicates: arr search --query '...'"]
    D --> E["5. Agent selects module & validates: arr classify"]
    E --> F["6. Agent saves requirement: arr save"]
    F --> G["7. Agent reports Requirement ID & destination Markdown file"]

    class A,B,C,D,E,F,G default
```

- **Auto-Initializes Project (First Time):** The agent automatically runs `arr register .` to configure `.requirement-router/modules.json` in your workspace (if missing).
- **Deduplication Check:** The agent checks previous requirements first. If a matching requirement exists, it notifies you instead of overwriting.
- **Business Area Classification:** The agent determines the appropriate module (`students`, `teachers`, `reports`, etc.) and validates rules via `arr classify`.
- **Markdown Persistence:** The requirement is appended to the corresponding Markdown file in the protected directory (e.g., `.requirement-router/requirements/students/student-requirement.md`).
- **Outcome Report:** The agent reports back:
  - Requirement ID: e.g. `REQ-STU-0001`
  - Module: `students`
  - Destination file path: `.requirement-router/requirements/students/student-requirement.md`
  - Acceptance Criteria checklist.

### 3. Manual CLI Usage

If you prefer to run or inspect commands manually from your terminal or PowerShell:

```bash
# 1. Register project (auto-scans codebase and discovers modules into modules.json)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr register .

# 2. View registered modules
uvx --from git+https://github.com/phuongsky/ai-agent-router arr list-modules

# 3. Search existing requirements
uvx --from git+https://github.com/phuongsky/ai-agent-router arr search --query "birth date"

# 4. Manually save a requirement
uvx --from git+https://github.com/phuongsky/ai-agent-router arr save --module students --title "Add birth date" --criteria "Display birth date dd/mm/yyyy" --criteria "Allow filtering by birth year"
```

### 4. Core Safety Principles

- **No Application Code Modification:** Recording a requirement only modifies specification Markdown files; it never touches application source code unless you separately ask: "Please implement requirement REQ-STU-0001".
- **No Automatic Git Commit/Push:** You maintain full authority over Git commits and remote pushes.
- **Flexible Module Customization:** You can edit `.requirement-router/modules.json` at any time to add, rename, or adjust business modules and aliases suited to your domain.

## License

Apache-2.0. Contributions are welcome.
