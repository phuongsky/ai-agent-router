# Design Specification: Universal Agent Skill & CLI for AI Requirement Router

- **Date:** 2026-11-28
- **Project:** `ai-agent-router` (formerly `ai-requirement-router`)
- **Status:** Approved Draft

---

## 1. Executive Summary

This specification defines the transformation of the AI Requirement Router repository into a portable, IDE-agnostic **Universal Agent Skill** and JSON CLI callable via `uvx`.

### Problem Statement
Currently, integrating the AI Requirement Router requires cloning the repository, creating a virtual environment, running `pip install -e .`, copying rules to `AGENTS.md`, and setting up an MCP server config. This creates significant adoption friction across different AI Agent IDEs (Cursor, Claude Code, Codex, Antigravity, GitHub Copilot, Windsurf).

### Solution
1. **Primary Interface:** Portable Agent Skill (`skills/requirement-router/SKILL.md`) installable via `npx skills add phuongsky/ai-agent-router --skill requirement-router -g`.
2. **Execution Runtime:** Standardized JSON CLI (`arr`) executed dynamically via `uvx` without needing local repo cloning or persistent environment setup.
3. **Core Business Logic Preservation:** Python Router Core (`src/requirement_router/core.py`) remains the single source of truth for validation, safe relative path traversal, deduplication hashing, and atomic Markdown persistence.
4. **Secondary Interface:** MCP server (`server.py`) is retained as an optional adapter.

---

## 2. Architecture & Components

```
User Request / Feature / Bug
        │
        ▼
   Agent IDE (Claude Code, Cursor, Codex, Antigravity, etc.)
        │ (Reads Skill instructions)
        ▼
   Agent Skill (skills/requirement-router/SKILL.md)
        │ (Invokes shell command via uvx)
        ▼
   CLI Layer (src/requirement_router/cli.py)
        │ (Validates input, outputs uniform JSON envelope)
        ▼
   Core Logic (src/requirement_router/core.py)
   ├── Project Registry (~/.arr/projects.json or %LOCALAPPDATA%/AIRequirementRouter)
   ├── Module Registry (<project_root>/.requirement-router/modules.json)
   └── Markdown Storage (<project_root>/requirements/<module>/...)
```

### 2.1 Component Responsibilities

1. **`src/requirement_router/core.py`**:
   - `register_project(project_id, name, path)`: Registers or updates project path in registry; initializes default modules if missing; strictly preserves existing configuration.
   - `find_project_by_path(path)`: Discovers registered project containing the specified directory path.
   - `auto_register_project(path, project_id=None, name=None)`: Resolves path, generates a URL-safe slug ID from folder name if `project_id` is omitted, and registers the project safely.
   - `get_projects()`, `get_project(project_id)`: Registry queries.
   - `get_modules(project)`: Validates and retrieves module list from `.requirement-router/modules.json`.
   - `safe_path(root, rel_path)`: Guarantees path cannot escape the project root directory.
   - `classify(project_id, request_text, ai_module, ai_type)`: Validates agent's semantic module choice against rules and confidence threshold.
   - `save_requirement(project_id, request_text, ai_module, ...)`: Performs duplicate fingerprint detection and atomic file append.
   - `search_requirements(project_id, query, limit)`: Fast search across requirement files.

2. **`src/requirement_router/cli.py`**:
   - Implements subcommands:
     - `list-projects`
     - `list-modules`
     - `classify`
     - `save`
     - `search`
     - `register`
   - Formats all standard outputs into the unified JSON envelope.
   - Enforces exit code conventions (0 for success, 1 for errors).
   - Sanitizes and parses command line arguments (e.g. multi-value `--criteria`, positional and option path arguments).

3. **`src/requirement_router/server.py`**:
   - Retains FastMCP tool declarations (`arr_list_projects`, `arr_list_modules`, `arr_classify`, `arr_save`, `arr_search`).
   - Delegates directly to `core.py`.

4. **`skills/requirement-router/`**:
   - `SKILL.md`: Main instructions with standard frontmatter. Guides the agent to check `uv`, auto-resolve/register projects, inspect modules, search existing requirements, perform semantic classification, and execute CLI commands.
   - `references/cli-reference.md`: Detailed CLI syntax and response schema for agent reference.

---

## 3. CLI Specification & JSON Schema

All commands output exclusively valid JSON to `stdout`. Diagnostic messages (if any) go to `stderr`.

### 3.1 Response Envelopes

#### Success Envelope (Exit Code: 0)
```json
{
  "success": true,
  "data": { ... },
  "error": null
}
```

#### Failure Envelope (Exit Code: 1)
```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "ERROR_CODE_STRING",
    "message": "Human-readable explanation of error."
  }
}
```

Standard Error Codes:
- `PROJECT_NOT_FOUND`: Specified project ID does not exist in registry.
- `PROJECT_UNRESOLVED`: Current working directory does not match any registered project and `--project` was not provided.
- `INVALID_MODULE`: Module ID not found in project's module registry.
- `INVALID_ARGUMENT`: Missing required arguments or invalid values.
- `UNSAFE_PATH`: Attempted path traversal or outside-project access.
- `ROUTER_ERROR`: Core domain logic error.

### 3.2 Command Details

#### 1. `arr register`
- **Usage:** `arr register [PATH] [--id ID] [--name NAME] [--json]`
- **Behavior:**
  - `PATH` defaults to `.` if omitted.
  - If `--id` is omitted: generates a slug from folder name (lowercase alphanumeric and hyphens).
  - If `--name` is omitted: uses folder name.
  - Creates `.requirement-router/modules.json` if absent using `default_modules()`. If file exists, leaves it completely untouched.
- **Data Payload:**
  ```json
  {
    "project_id": "demo-crm",
    "name": "Demo CRM",
    "root": "E:\\Web\\demo-crm",
    "modules_file": "E:\\Web\\demo-crm\\.requirement-router\\modules.json",
    "created_config": true
  }
  ```

#### 2. `arr list-projects`
- **Usage:** `arr list-projects [--json]`
- **Data Payload:**
  ```json
  {
    "registry": "C:\\Users\\OS\\AppData\\Local\\AIRequirementRouter\\projects.json",
    "projects": [
      {
        "id": "demo-crm",
        "name": "Demo CRM",
        "root": "E:\\Web\\demo-crm",
        "exists": true,
        "enabled": true
      }
    ]
  }
  ```

#### 3. `arr list-modules`
- **Usage:** `arr list-modules [--project PROJECT_ID] [--json]`
- **Behavior:** If `--project` is omitted, auto-detects from CWD.
- **Data Payload:**
  ```json
  {
    "project_id": "demo-crm",
    "modules": [
      {
        "id": "students",
        "name": "Students",
        "file": "requirements/students/student-requirement.md",
        "aliases": ["học viên", "student", "danh sách học viên"]
      }
    ]
  }
  ```

#### 4. `arr classify`
- **Usage:** `arr classify --request TEXT [--project PROJECT_ID] [--module MODULE] [--type TYPE] [--json]`
- **Behavior:** Validates semantic choice against module rules. If ambiguous or conflicting, returns `status: "needs_clarification"`.
- **Data Payload:** Matches `core.classify` output structure.

#### 5. `arr save`
- **Usage:** `arr save --module MODULE --title TITLE [--request TEXT] [--description DESC] [--type TYPE] [--criteria CRITERIA ...] [--related RELATED ...] [--project PROJECT_ID] [--json]`
- **Behavior:**
  - Multiple `--criteria` parameters append to list; also supports JSON string format (e.g. `'["C1", "C2"]'`) or semicolon-separated values.
  - Multiple `--related` parameters or comma-separated values.
  - Prevents exact and fuzzy duplicates.
- **Data Payload:**
  ```json
  {
    "status": "saved",
    "project_id": "demo-crm",
    "module": "students",
    "requirement_id": "REQ-STU-0001",
    "file": "E:\\Web\\demo-crm\\requirements\\students\\student-requirement.md",
    "fingerprint": "a1b2c3d4..."
  }
  ```

#### 6. `arr search`
- **Usage:** `arr search --query QUERY [--project PROJECT_ID] [--limit LIMIT] [--json]`
- **Data Payload:**
  ```json
  {
    "results": [
      {
        "module": "students",
        "file": "E:\\Web\\demo-crm\\requirements\\students\\student-requirement.md",
        "line": 42,
        "text": "## REQ-STU-0001: Thêm cột ngày sinh"
      }
    ]
  }
  ```

---

## 4. Package & Runtime Configuration

### 4.1 `pyproject.toml`
- Package name updated to `ai-agent-router`.
- Version incremented to `2.1.0`.
- Scripts configured:
  ```toml
  [project.scripts]
  arr = "requirement_router.cli:main"
  arr-mcp = "requirement_router.server:main"
  ```

### 4.2 Portable `uvx` Execution
- From Git source (immediate distribution):
  ```bash
  uvx --from git+https://github.com/phuongsky/ai-agent-router arr --help
  ```
- From PyPI (post-release):
  ```bash
  uvx --from ai-agent-router arr --help
  ```

---

## 5. Agent Skill (`skills/requirement-router/SKILL.md`)

### 5.1 Frontmatter
```yaml
---
name: requirement-router
description: Capture, classify, deduplicate, and save software requirements across project modules using AI Requirement Router. Use when the user asks to record a requirement, feature request, bug, enhancement, change request, module classification, search existing requirements, or review previously recorded requirements.
---
```

### 5.2 Operating Principles for Agents
1. **Never alter project source code** during requirement capture.
2. **Never guess or invent** business requirements or acceptance criteria.
3. **Execute via shell CLI** (`uvx ... arr`) returning uniform JSON envelopes.
4. **Auto-register** project if uninitialized (`arr register .`).
5. **Deduplicate before saving** (`arr search`).
6. **Classify first**; ask clarifying question if classification returns `needs_clarification`.
7. **Report outcomes clearly** with generated Requirement ID and destination Markdown file.

---

## 6. Testing Plan

A dedicated test suite in `tests/test_cli.py` and updated `tests/test_core.py` covering:
1. `arr register .`: slug generation, config creation, existing config preservation.
2. `arr list-projects`, `arr list-modules`: directory discovery, project auto-resolution from CWD.
3. `arr classify`: status `classified` vs `needs_clarification`.
4. `arr save`: repeatable `--criteria`, duplicate detection, file content verification.
5. `arr search`: query matching.
6. Envelope consistency: 100% of CLI outputs wrapped in `{success, data, error}`.
7. Exit code verification: 0 on success, 1 on errors.
8. Tests structured using standard `unittest.TestCase` to run cleanly without external test dependencies.

---

## 7. Migration & Documentation

1. `README.md`: Document installation via `npx skills add`, `uvx` usage, project bootstrap via `arr register .`, and mark MCP as optional.
2. `AGENTS.md`: Update instructions to reference the CLI-based universal skill workflow.
