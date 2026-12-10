# Universal Agent Skill & JSON CLI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform the AI Requirement Router into a portable, IDE-agnostic Universal Agent Skill with a standardized JSON CLI (`arr`) executable via `uvx` without needing local repo cloning or manual virtualenv setup.

**Architecture:** The core logic in `core.py` remains the single source of truth for safe path resolution, deduplication hashing, and requirement persistence. `cli.py` is expanded into a complete CLI layer providing 6 subcommands returning uniform `{ success, data, error }` JSON envelopes. The skill in `skills/requirement-router/SKILL.md` is updated to guide any AI agent to use `uvx ... arr` via shell.

**Tech Stack:** Python 3.11+, Standard Library (`argparse`, `json`, `hashlib`, `pathlib`, `unittest`), `mcp` (optional server adapter), `hatchling` (build system).

**Spec:** [docs/superpowers/specs/2026-11-28-universal-agent-skill-design.md](file:///e:/Project/ai-requirement-router-ce/docs/superpowers/specs/2026-11-28-universal-agent-skill-design.md)

## Global Constraints

- Never modify user application source code during requirement capture.
- Package name must be `ai-agent-router` with CLI entrypoint `arr`.
- Every CLI command must output valid JSON envelope (`{ success, data, error }`) on stdout.
- Exit code 0 for success, exit code 1 for domain/argument errors.
- Never overwrite existing `.requirement-router/modules.json` during project registration.
- Do not commit, push, or delete files outside of designated project directories.
- All tests must be runnable using standard library `unittest` (compatible with `pytest`).

---

### Task 1: Extend Core with Project Discovery and Auto-Registration

**Files:**
- Modify: `src/requirement_router/core.py:80-160`
- Test: `tests/test_core.py`

**Interfaces:**
- Consumes: `load_registry()`, `save_registry()`, `default_modules()`, `CONFIG_NAME`, `MODULES_NAME`
- Produces:
  - `slugify(text: str) -> str`: Generates URL-safe, hyphenated project slug.
  - `find_project_by_path(path: str | Path | None = None) -> dict[str, Any] | None`: Discovers registered project containing the given path (defaults to CWD).
  - `auto_register_project(path: str | Path = ".", project_id: str = "", name: str = "") -> dict[str, Any]`: Automatically determines project root, generates slug ID if omitted, calls `register_project`, and tracks whether `modules.json` was freshly initialized.

- [ ] **Step 1: Write unit tests for slugify, find_project_by_path, and auto_register_project**

In `tests/test_core.py`:
```python
def test_slugify():
    assert core.slugify("My CRM App") == "my-crm-app"
    assert core.slugify("Học Viện 123") == "hoc-vien-123"
    assert core.slugify("---special@#name---") == "special-name"


def test_auto_register_and_find(isolated_home, tmp_path):
    new_proj = tmp_path / "custom-service"
    new_proj.mkdir()
    res = core.auto_register_project(path=new_proj)
    assert res["project_id"] == "custom-service"
    assert res["created_config"] is True

    # Finding by path inside project
    sub_dir = new_proj / "src" / "deep"
    sub_dir.mkdir(parents=True)
    found = core.find_project_by_path(sub_dir)
    assert found is not None
    assert found["id"] == "custom-service"

    # Re-register preserves existing modules.json
    res2 = core.auto_register_project(path=new_proj)
    assert res2["created_config"] is False
```

- [ ] **Step 2: Run test to verify failure**

Run: `& "C:\Users\OS\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m unittest tests/test_core.py`
Expected: FAIL (AttributeError: module 'requirement_router.core' has no attribute 'slugify')

- [ ] **Step 3: Implement minimal code in `src/requirement_router/core.py`**

Add `slugify`, `find_project_by_path`, and `auto_register_project` in `core.py`:
```python
def slugify(text: str) -> str:
    cleaned = normalize(text)
    slug = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return slug or "project"


def find_project_by_path(path: str | Path | None = None) -> dict[str, Any] | None:
    target = Path(path if path is not None else Path.cwd()).expanduser().resolve()
    for item in get_projects():
        if not item.get("enabled", True):
            continue
        root = Path(item["root"]).expanduser().resolve()
        try:
            target.relative_to(root)
            item = dict(item)
            item["root"] = str(root)
            return item
        except ValueError:
            continue
    return None


def auto_register_project(path: str | Path = ".", project_id: str = "", name: str = "") -> dict[str, Any]:
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise RouterError(f"Project directory does not exist: {root}")
    clean_id = (project_id.strip() if project_id else slugify(root.name))
    clean_name = name.strip() or root.name

    modules_path = root / CONFIG_NAME / MODULES_NAME
    created_config = not modules_path.exists()
    reg = register_project(clean_id, clean_name, str(root))
    reg["created_config"] = created_config
    return reg
```

- [ ] **Step 4: Run test to verify it passes**

Run: `& "C:\Users\OS\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m unittest tests/test_core.py`
Expected: PASS

---

### Task 2: Implement Complete JSON CLI in `src/requirement_router/cli.py`

**Files:**
- Modify: `src/requirement_router/cli.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `core.auto_register_project`, `core.get_projects`, `core.get_project`, `core.get_modules`, `core.find_project_by_path`, `core.classify`, `core.save_requirement`, `core.search_requirements`, `core.RouterError`, `core.REGISTRY_PATH`
- Produces:
  - `build_parser() -> argparse.ArgumentParser`
  - `cli_output(success: bool, data: Any = None, error_code: str | None = None, message: str | None = None) -> str`
  - `main(args: list[str] | None = None) -> int`

- [ ] **Step 1: Write CLI unit tests in `tests/test_cli.py`**

Create `tests/test_cli.py` testing:
1. `arr register .` returning `{success: true, data: {project_id, ...}}`.
2. `arr list-projects` returning project list.
3. `arr list-modules` with auto-project detection from CWD.
4. `arr classify` output envelope and status.
5. `arr save` handling multiple `--criteria` flags.
6. `arr search` returning search result list.
7. Error envelope and exit code 1 for non-existent project or missing args.

- [ ] **Step 2: Run test to verify failure**

Run: `& "C:\Users\OS\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m unittest tests/test_cli.py`
Expected: FAIL (missing commands or formats)

- [ ] **Step 3: Implement `cli.py`**

Overhaul `src/requirement_router/cli.py`:
- Custom `ArgumentParser` that does not print help to stdout on error but raises/handles cleanly.
- Envelope formatter:
  ```python
  def cli_envelope(success: bool, data: Any = None, code: str | None = None, message: str | None = None) -> dict[str, Any]:
      return {
          "success": success,
          "data": data,
          "error": None if success else {"code": code or "ERROR", "message": message or "Unknown error"},
      }
  ```
- Subcommands:
  - `register`: `path` (nargs="?", default="."), `--id`, `--name`, `--path`
  - `list-projects` (alias: `list`)
  - `list-modules` (alias: `modules`): `--project` (optional, falls back to `find_project_by_path`)
  - `classify`: `--request` (or `--text`), `--project`, `--module`, `--type`
  - `save`: `--module`, `--title`, `--request`, `--description`, `--type`, `--criteria` (action="append"), `--related` (action="append"), `--project`
  - `search`: `--query`, `--project`, `--limit`
- Support `--json` flag on all subcommands (and top level) — always outputs JSON envelope.
- Criteria parser: handles list of strings, semicolons, and JSON arrays.
- Return exit code 0 on success, exit code 1 on failure.

- [ ] **Step 4: Run test to verify it passes**

Run: `& "C:\Users\OS\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m unittest tests/test_cli.py`
Expected: PASS

---

### Task 3: Update `pyproject.toml` Package Metadata

**Files:**
- Modify: `pyproject.toml`

**Interfaces:**
- Consumes: Package metadata configuration
- Produces: Package `ai-agent-router` version `2.1.0` with scripts `arr` and `arr-mcp`

- [ ] **Step 1: Update `pyproject.toml`**

Change:
- `name = "ai-agent-router"`
- `version = "2.1.0"`
- `description = "Universal, IDE-agnostic requirement router and agent skill for AI coding assistants"`
- Ensure `[project.scripts]` has:
  ```toml
  arr = "requirement_router.cli:main"
  arr-mcp = "requirement_router.server:main"
  ```
- Keep hatch build target and python versions `>=3.11`.

- [ ] **Step 2: Validate package metadata**

Check:
```bash
python -c "import tomllib; tomllib.loads(open('pyproject.toml', 'rb').read())"
```

---

### Task 4: Rewrite Agent Skill & Create CLI Reference

**Files:**
- Modify: `skills/requirement-router/SKILL.md`
- Create: `skills/requirement-router/references/cli-reference.md`

**Interfaces:**
- Consumes: Design spec instructions and CLI subcommands
- Produces: Standalone, portable Agent Skill for any AI Agent

- [ ] **Step 1: Write `skills/requirement-router/references/cli-reference.md`**

Document all 6 commands with examples, options, JSON schemas, error codes, and tips for agents.

- [ ] **Step 2: Rewrite `skills/requirement-router/SKILL.md`**

Write standard Agent Skills frontmatter:
- `name: requirement-router`
- `description: Capture, classify, deduplicate, and save software requirements across project modules using AI Requirement Router...`
Document complete autonomous workflow:
1. Runtime check: `uv` and `uvx --from git+https://github.com/phuongsky/ai-agent-router arr`
2. Auto-resolve & register project (`arr register .`)
3. Inspect modules (`arr list-modules`)
4. Search existing requirements (`arr search --query ...`)
5. Semantic classification (`arr classify --request ... --module ...`)
6. Save requirement (`arr save ...`)
7. Reporting format (Requirement ID, module, file path, summary)
8. Safety gates (never touch source code, never commit/push, never guess requirements)

---

### Task 5: End-to-End Test Suite Verification

**Files:**
- Modify: `tests/test_core.py`
- Modify: `tests/test_cli.py`

**Interfaces:**
- Consumes: Complete core and cli functionality
- Produces: 100% green test execution

- [ ] **Step 1: Run comprehensive tests**

Run:
`& "C:\Users\OS\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m unittest discover tests -v`
Expected: ALL PASS with 0 failures, 0 errors.

- [ ] **Step 2: Verify direct CLI command invocation**

Run test invocations via CLI entrypoint (`python -m requirement_router.cli ...`) to verify output envelope on real shell executions.

---

### Task 6: Documentation Update

**Files:**
- Modify: `README.md`
- Modify: `AGENTS.md`

**Interfaces:**
- Consumes: Final project architecture
- Produces: Updated, clean documentation

- [ ] **Step 1: Update `README.md`**
  - Highlight `npx skills add phuongsky/ai-agent-router --skill requirement-router -g` as primary installation method.
  - Showcase `uvx --from git+https://github.com/phuongsky/ai-agent-router arr` execution.
  - Provide CLI usage guide for `arr register .`, `list-modules`, `classify`, `save`, `search`.
  - Move MCP setup to optional integration section.

- [ ] **Step 2: Update `AGENTS.md`**
  - Align with the universal skill workflow.
