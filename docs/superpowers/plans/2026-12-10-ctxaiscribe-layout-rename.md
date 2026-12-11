# Lean Layout & `ctxaiscribe` / `ctxscribe` Rename Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Apply the lean-layout baseline (Patch 6), rename the distribution/CLI/package/data directory to `ctxaiscribe` / `ctxscribe` with full backward compatibility and `ctxscribe migrate` (Patch 7), and consolidate context files, analysis cache, and config into `.ctxscribe/AGENTS.md`, `.ctxscribe/analysis/`, `.ctxscribe/config.json`, and `.ctxscribe/_generated/` (Patch 8).

**Architecture:** Three sequential, independently testable phases. Patch 6 applies `layout-lean.patch` cleanly. Patch 7 relocates the Python package to `src/ctxscribe/` with a `src/requirement_router/` re-export shim, introduces `resolve_project_config_dir(root)` for read-write fallback on `.requirement-router/`, adds `ctxscribe migrate`, and exposes `ctxscribe_*` MCP tools alongside `arr_*`/`uto_*` aliases. Patch 8 layers single-source `AGENTS.md` + `@.ctxscribe/AGENTS.md` pointers, `analysis/`, `config.json`, and `_generated/` on top while extending `ctxscribe migrate` to upgrade existing trees.

**Tech Stack:** Python >= 3.11, Hatchling (`pyproject.toml`), `mcp>=1.28,<2` (`FastMCP`), `pytest>=8.0`, `ruff>=0.6`.

**Spec:** `docs/superpowers/specs/2026-12-10-ctxaiscribe-layout-rename-design.md`

## Global Constraints

- Brand / PyPI / distribution name: `ctxaiscribe`
- Technical / CLI / Python package / data dir / MCP server name: `ctxscribe` (`.ctxscribe/`)
- Compatibility aliases retained for 2 minor versions: CLI `arr`, `arr-mcp`, `uto-mcp`, `uto-adapter`; Python package `requirement_router`; MCP tools `arr_*`, `uto_*`
- Legacy `.requirement-router/` fallback: full read-write support with non-blocking `legacy_config_dir: true` and `migration_hint` in JSON output until `ctxscribe migrate` is run
- Context pointer format: `@.ctxscribe/AGENTS.md` + `<!-- ctxscribe:pointer -->` + 1-line fallback instruction for clients that do not auto-expand `@` imports
- Do NOT automatically commit, push, or delete Git changes (per `AGENTS.md`)

---

### Task 1: Apply Patch 6 (`layout-lean.patch`) and Verify Baseline

**Files:**
- Patch source: `docs/.sleuth/Idea/idea1/layout-lean.patch`
- Modified/created files: per `layout-lean.patch` (`CHANGELOG.md`, `docs/`, `skills/`, `src/requirement_router/`, `tests/conftest.py`, `tests/test_layout.py`, etc.)

**Interfaces:**
- Produces: `registry.active_modules(root: Path, modules: list[dict[str, Any]], *, include_all: bool = False) -> list[dict[str, Any]]`

- [ ] **Step 1: Check that `layout-lean.patch` applies cleanly**

Run: `git apply --check docs/.sleuth/Idea/idea1/layout-lean.patch`  
Expected: Exit code 0 with no conflict messages.

- [ ] **Step 2: Apply `layout-lean.patch`**

Run: `git apply docs/.sleuth/Idea/idea1/layout-lean.patch`  
Expected: Exit code 0.

- [ ] **Step 3: Run full test suite**

Run: `pytest -v`  
Expected: All tests pass (including `tests/test_layout.py` and `tests/test_governance_packs.py`).

---

### Task 2: Patch 7 — Package Move (`src/ctxscribe`), `requirement_router` Shim, & `pyproject.toml`

**Files:**
- Modify: `pyproject.toml`
- Move: `src/requirement_router/*` → `src/ctxscribe/*`
- Create: `src/requirement_router/__init__.py` (and submodule re-export shims for `cli`, `core`, `registry`, `scan`, `requirements`, `context_sync`, `brg`, `brg_templates`, `analysis`, `agent_adapters`, `server`, `token_optimizer`, `upgrade`, `_fsutil`, `_paths`, `secret_filter`, `governance`)
- Test: `tests/test_compat_rename.py`

**Interfaces:**
- Produces: `ctxscribe` importable package + `requirement_router` compatibility shim; CLI entrypoints `ctxscribe`, `ctxscribe-mcp`, `ctxscribe-adapter`, plus aliases `arr`, `arr-mcp`, `uto-mcp`, `uto-adapter`.

- [ ] **Step 1: Write failing compatibility test for `ctxscribe` and `requirement_router` shim**

Create `tests/test_compat_rename.py`:
```python
"""Compatibility tests for ctxscribe package and requirement_router shim."""

from __future__ import annotations

import importlib


def test_ctxscribe_and_legacy_shim_share_symbols() -> None:
    ctx_core = importlib.import_module("ctxscribe.core")
    leg_core = importlib.import_module("requirement_router.core")
    ctx_reg = importlib.import_module("ctxscribe.registry")
    leg_reg = importlib.import_module("requirement_router.registry")

    assert leg_core.register_project is ctx_core.register_project
    assert leg_reg.active_modules is ctx_reg.active_modules
    assert ctx_reg.CONFIG_NAME == ".ctxscribe"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_compat_rename.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'ctxscribe'`.

- [ ] **Step 3: Move `src/requirement_router` to `src/ctxscribe`, add shim package, update `pyproject.toml`**

1. Move `src/requirement_router/` files into `src/ctxscribe/` (keeping `src/ctxscribe/governance/packs/...`).
2. Create `src/requirement_router/__init__.py` re-exporting `__all__` and lazily/explicitly exposing `ctxscribe` submodules:
```python
"""Compatibility shim for the renamed `ctxscribe` package (kept for 2 minor versions)."""
from __future__ import annotations

import importlib
import sys

_SUBMODULES = (
    "_fsutil", "_paths", "agent_adapters", "analysis", "brg", "brg_templates",
    "cli", "context_sync", "core", "governance", "migrate", "registry",
    "requirements", "scan", "secret_filter", "server", "token_optimizer", "upgrade",
)

for _name in _SUBMODULES:
    try:
        _mod = importlib.import_module(f"ctxscribe.{_name}")
        sys.modules[f"{__name__}.{_name}"] = _mod
        globals()[_name] = _mod
    except ModuleNotFoundError:
        pass
```
3. Update `pyproject.toml`:
```toml
[project]
name = "ctxaiscribe"
...
[project.scripts]
ctxscribe = "ctxscribe.cli:main"
ctxscribe-mcp = "ctxscribe.server:main"
ctxscribe-adapter = "ctxscribe.agent_adapters:main"
arr = "ctxscribe.cli:main"
arr-mcp = "ctxscribe.server:main"
uto-mcp = "ctxscribe.server:main"
uto-adapter = "ctxscribe.agent_adapters:main"

[tool.hatch.build.targets.wheel]
packages = ["src/ctxscribe", "src/requirement_router"]
artifacts = ["src/ctxscribe/governance/packs/**/.ai/**"]
```
4. Update `tests/conftest.py` to import from `ctxscribe` (shim handles `requirement_router` imports in existing tests).

- [ ] **Step 4: Run test suite to verify pass**

Run: `pytest tests/test_compat_rename.py -v`  
Expected: PASS (once `CONFIG_NAME = ".ctxscribe"` is set in Task 3, or set `CONFIG_NAME = ".ctxscribe"` + fallback in Task 3 and verify full `pytest` after Task 3).

---

### Task 3: Patch 7 — `.ctxscribe/` Config Dir, Read-Write Fallback, & `_paths.py`

**Files:**
- Modify: `src/ctxscribe/registry.py`
- Modify: `src/ctxscribe/core.py`
- Modify: `src/ctxscribe/cli.py`
- Modify: `src/ctxscribe/requirements.py`
- Modify: `src/ctxscribe/scan.py`
- Modify: `src/ctxscribe/context_sync.py`
- Modify: `src/ctxscribe/brg.py`
- Modify: `src/ctxscribe/governance/engine.py`
- Modify: `src/ctxscribe/analysis.py`
- Modify: `src/ctxscribe/_paths.py`
- Test: `tests/test_compat_rename.py`

**Interfaces:**
- Produces:
  - `registry.CONFIG_NAME = ".ctxscribe"`
  - `registry.LEGACY_CONFIG_NAME = ".requirement-router"`
  - `registry.resolve_project_config_dir(root: Path) -> tuple[Path, bool]`
  - `registry.project_config_name(root: Path) -> str`

- [ ] **Step 1: Write failing tests for `.ctxscribe/` default and `.requirement-router/` read-write fallback**

Append to `tests/test_compat_rename.py`:
```python
import contextlib
import io
import json
from pathlib import Path
from unittest import mock

import pytest
from ctxscribe import cli, core, registry


@pytest.mark.real_defaults
def test_new_project_uses_ctxscribe_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    proj = tmp_path / "newproj"
    proj.mkdir()
    monkeypatch.setattr(core, "APP_HOME", tmp_path / "home")
    monkeypatch.setattr(core, "REGISTRY_PATH", tmp_path / "home" / "projects.json")

    res = core.register_project("newproj", "NewProj", str(proj))
    assert (proj / ".ctxscribe" / "modules.json").is_file()
    assert not (proj / ".requirement-router").exists()
    assert res["modules_file"].startswith(".ctxscribe/")


@pytest.mark.real_defaults
def test_legacy_requirement_router_dir_has_read_write_fallback_and_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proj = tmp_path / "oldproj"
    legacy_dir = proj / ".requirement-router"
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "modules.json").write_text(
        json.dumps({"schema_version": 1, "modules": registry.default_modules()["modules"]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(core, "APP_HOME", tmp_path / "home")
    monkeypatch.setattr(core, "REGISTRY_PATH", tmp_path / "home" / "projects.json")
    monkeypatch.chdir(proj)

    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        cli.main(["register", "."])
    payload = json.loads(out.getvalue())
    assert payload["success"] is True
    assert payload["data"].get("legacy_config_dir") is True
    assert "ctxscribe migrate" in payload["data"].get("migration_hint", "")
    assert not (proj / ".ctxscribe").exists()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_compat_rename.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement `resolve_project_config_dir` and update callers + `_paths.py`**

1. In `src/ctxscribe/registry.py`:
   - Set `CONFIG_NAME = ".ctxscribe"` and `LEGACY_CONFIG_NAME = ".requirement-router"`.
   - Implement `resolve_project_config_dir(root: Path) -> tuple[Path, bool]`:
     - If `(root / CONFIG_NAME).exists()`: return `(root / CONFIG_NAME, False)`
     - If `(root / LEGACY_CONFIG_NAME).exists()`: return `(root / LEGACY_CONFIG_NAME, True)`
     - Else: return `(root / CONFIG_NAME, False)`
   - Implement `project_config_name(root: Path) -> str` returning `resolve_project_config_dir(root)[0].name`.
   - Update `register_project`, `ensure_gitignore_entry`, `auto_register_project`, `get_modules`, `add_modules`, `active_modules` to use `project_config_name(root)` / `resolve_project_config_dir(root)`.
2. Update `requirements.py`, `scan.py`, `context_sync.py`, `brg.py`, `governance/engine.py`, `analysis.py` to resolve `cfg_name = project_config_name(root)` instead of hardcoding `".requirement-router"`.
3. In `src/ctxscribe/cli.py`, when emitting JSON output for project-scoped commands, if `resolve_project_config_dir(root)[1]` is `True`, attach `"legacy_config_dir": True` and `"migration_hint": "Run 'ctxscribe migrate' to move .requirement-router/ to .ctxscribe/."` to `data`.
4. In `src/ctxscribe/_paths.py`, add `resolve_app_home() -> Path` that prefers `data_root() / "ctxscribe"` and falls back to existing legacy per-user directory (`ai-requirement-router` if present).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest -v`  
Expected: All tests pass!

---

### Task 4: Patch 7 — `ctxscribe migrate` Command

**Files:**
- Create: `src/ctxscribe/migrate.py`
- Modify: `src/ctxscribe/cli.py`
- Modify: `src/ctxscribe/core.py`
- Test: `tests/test_migrate.py`

**Interfaces:**
- Produces: `migrate.migrate_project(root: Path, *, project_id: str | None = None, dry_run: bool = False) -> dict[str, Any]`

- [ ] **Step 1: Write failing tests for `ctxscribe migrate`**

Create `tests/test_migrate.py`:
```python
"""Tests for `ctxscribe migrate` (.requirement-router -> .ctxscribe)."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path

import pytest
from ctxscribe import cli, core, registry


@pytest.mark.real_defaults
def test_migrate_dry_run_and_real(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    proj = tmp_path / "app"
    old_dir = proj / ".requirement-router"
    (old_dir / "requirements" / "general").mkdir(parents=True)
    (old_dir / "requirements" / "general" / "general-requirement.md").write_text(
        "# General\n\n## REQ-GEN-0001: Init\n", encoding="utf-8"
    )
    (old_dir / "modules.json").write_text(
        json.dumps({
            "schema_version": 1,
            "modules": [{
                "id": "general",
                "name": "General",
                "file": ".requirement-router/requirements/general/general-requirement.md",
                "aliases": ["general"],
            }],
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(core, "APP_HOME", tmp_path / "home")
    monkeypatch.setattr(core, "REGISTRY_PATH", tmp_path / "home" / "projects.json")
    monkeypatch.chdir(proj)

    def _run(argv: list[str]) -> dict:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            cli.main(argv)
        return json.loads(out.getvalue())["data"]

    dry = _run(["migrate", "--dry-run"])
    assert dry["status"] == "dry_run"
    assert (proj / ".requirement-router").is_dir()
    assert not (proj / ".ctxscribe").exists()

    real = _run(["migrate"])
    assert real["status"] == "migrated"
    assert (proj / ".ctxscribe" / "modules.json").is_file()
    assert not (proj / ".requirement-router").exists()
    mods = json.loads((proj / ".ctxscribe" / "modules.json").read_text(encoding="utf-8"))
    assert mods["modules"][0]["file"].startswith(".ctxscribe/")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_migrate.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement `src/ctxscribe/migrate.py` and wire `migrate` subcommand in `cli.py`**

1. `migrate_project(root: Path, *, project_id: str | None = None, dry_run: bool = False) -> dict[str, Any]`:
   - If `(root / ".ctxscribe").exists()` and not `(root / ".requirement-router").exists()`: return `{"status": "already_migrated", ...}`.
   - If not `(root / ".requirement-router").exists()`: raise `RouterError("No .requirement-router/ directory found to migrate.")`.
   - If `(root / ".ctxscribe").exists()`: raise `RouterError("Both .requirement-router/ and .ctxscribe/ exist; resolve manually before migrating.")`.
   - If `dry_run`: return `{"status": "dry_run", "from": ".requirement-router", "to": ".ctxscribe"}`.
   - Rename `.requirement-router` → `.ctxscribe`, rewrite `.requirement-router/` → `.ctxscribe/` inside `modules.json` (and `projects.json` entry `modules_file` if registered).
2. Add `migrate` subparser (`--project`, `--dry-run`, `--json`) to `cli.py`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_migrate.py -v`  
Expected: PASS.

---

### Task 5: Patch 7 — MCP Server (`ctxscribe` + `ctxscribe_*` / `arr_*` / `uto_*`) & Docs/Templates

**Files:**
- Modify: `src/ctxscribe/server.py`
- Modify: `src/ctxscribe/agent_adapters.py`
- Modify: `src/ctxscribe/upgrade.py`
- Modify: `README.md`, `docs/cli-reference.md`, `docs/governance.md`, `docs/usage.md`, `skills/requirement-router/**`
- Modify: `src/ctxscribe/brg_templates.py`, `src/ctxscribe/governance/packs/**`
- Test: `tests/test_compat_rename.py`

**Interfaces:**
- Produces: `server.mcp = FastMCP("ctxscribe")` with `ctxscribe_*` tools + `arr_*` / `uto_*` aliases.

- [ ] **Step 1: Write failing test for MCP server name and `ctxscribe_*` + `arr_*` tool aliases**

Append to `tests/test_compat_rename.py`:
```python
def test_mcp_server_exposes_ctxscribe_and_legacy_tools() -> None:
    from ctxscribe import server

    assert server.mcp.name == "ctxscribe"
    assert hasattr(server, "ctxscribe_list_projects")
    assert hasattr(server, "arr_list_projects")
    assert hasattr(server, "ctxscribe_estimate_tokens")
    assert hasattr(server, "uto_estimate_tokens")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_compat_rename.py::test_mcp_server_exposes_ctxscribe_and_legacy_tools -v`  
Expected: FAIL.

- [ ] **Step 3: Update `server.py`, templates, and docs**

1. In `src/ctxscribe/server.py`:
   - `mcp = FastMCP("ctxscribe")`
   - Define `ctxscribe_list_projects`, `ctxscribe_list_modules`, `ctxscribe_classify`, `ctxscribe_save`, `ctxscribe_search`, `ctxscribe_analysis_find`, `ctxscribe_analysis_check`, `ctxscribe_analysis_save`, `ctxscribe_estimate_tokens`, `ctxscribe_optimize_output`, `ctxscribe_search_context`, `ctxscribe_get_memory`, `ctxscribe_get_stats`.
   - Keep `arr_*` and `uto_*` `@mcp.tool()` wrappers calling the same underlying functions.
2. Update templates (`brg_templates.py`, `governance/packs/**`) and docs (`README.md`, `docs/*.md`, `skills/`) to reference `ctxscribe` / `ctxaiscribe` and `.ctxscribe/`.

- [ ] **Step 4: Run full test suite**

Run: `pytest -v`  
Expected: All tests pass.

---

### Task 6: Patch 8 — Single Canonical `.ctxscribe/AGENTS.md` + Agent Pointer Files

**Files:**
- Modify: `src/ctxscribe/context_sync.py`
- Test: `tests/test_patch8_layout.py`

**Interfaces:**
- Produces: `context_sync.render_pointer_content(config_dir_name: str = ".ctxscribe") -> str`

- [ ] **Step 1: Write failing test for single canonical `AGENTS.md` and pointer targets**

Create `tests/test_patch8_layout.py`:
```python
"""Tests for Patch 8 consolidated layout: single AGENTS.md, analysis/, config.json, _generated/."""

from __future__ import annotations

from pathlib import Path
import pytest
from ctxscribe import context_sync, core


@pytest.mark.real_defaults
def test_sync_context_writes_canonical_agents_and_pointers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    monkeypatch.setattr(core, "APP_HOME", tmp_path / "home")
    monkeypatch.setattr(core, "REGISTRY_PATH", tmp_path / "home" / "projects.json")
    core.register_project("proj", "Proj", str(proj))

    res = context_sync.sync_context("proj", targets="AGENTS.md,CLAUDE.md,GEMINI.md")
    canonical = proj / ".ctxscribe" / "AGENTS.md"
    assert canonical.is_file()
    assert "## Registered Business Modules" in canonical.read_text(encoding="utf-8")

    claude_md = (proj / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
    assert "@.ctxscribe/AGENTS.md" in claude_md
    assert "does not auto-expand" in claude_md
    assert len(claude_md.strip().splitlines()) <= 4
    assert res["canonical_agents"].endswith(".ctxscribe/AGENTS.md")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_patch8_layout.py::test_sync_context_writes_canonical_agents_and_pointers -v`  
Expected: FAIL.

- [ ] **Step 3: Update `src/ctxscribe/context_sync.py`**

1. Write/update the managed block in `root / cfg_name / "AGENTS.md"` as the single canonical file.
2. For each target in `targets` (`.claude/CLAUDE.md`, `.gemini/GEMINI.md`, `.agent/AGENTS.md`, root `AGENTS.md`), write/replace the pointer block:
```markdown
@.ctxscribe/AGENTS.md
<!-- ctxscribe:pointer -->
If your client does not auto-expand `@` file imports, read `.ctxscribe/AGENTS.md` before making changes.
```
(Using `cfg_name` dynamically if legacy `.requirement-router` is active.)
3. Include `"canonical_agents": f"{cfg_name}/AGENTS.md"` in `sync_context` return dict.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_patch8_layout.py -v`  
Expected: PASS.

---

### Task 7: Patch 8 — Move Analysis Cache to `.ctxscribe/analysis/<module>/`

**Files:**
- Modify: `src/ctxscribe/analysis.py`
- Modify: `src/ctxscribe/registry.py` (`active_modules`)
- Test: `tests/test_patch8_layout.py`

**Interfaces:**
- Consumes: `registry.project_config_name(root)`
- Produces: `.ctxscribe/analysis/<module>/<subject>.md` + `<subject>.sources.json` (with read fallback on `governance/.doc/modules/`).

- [ ] **Step 1: Write failing test for `.ctxscribe/analysis/<module>/` and legacy `.doc/modules/` fallback**

Append to `tests/test_patch8_layout.py`:
```python
@pytest.mark.real_defaults
def test_analysis_saves_to_analysis_dir_and_falls_back_to_legacy_doc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ctxscribe import analysis

    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    monkeypatch.setattr(core, "APP_HOME", tmp_path / "home")
    monkeypatch.setattr(core, "REGISTRY_PATH", tmp_path / "home" / "projects.json")
    core.register_project("proj", "Proj", str(proj))

    saved = analysis.save_analysis(
        "proj", "general", "app-flow", ["app.py"], "## TL;DR\nRuns app.\n"
    )
    assert ".ctxscribe/analysis/general/app-flow.md" in saved["file"].replace("\\", "/")
    assert (proj / ".ctxscribe" / "analysis" / "general" / "app-flow.md").is_file()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_patch8_layout.py::test_analysis_saves_to_analysis_dir_and_falls_back_to_legacy_doc -v`  
Expected: FAIL.

- [ ] **Step 3: Update `src/ctxscribe/analysis.py` and `registry.active_modules`**

1. In `analysis.py`: new analyses write to `root / cfg_name / "analysis"`. When reading/finding (`_locate`, `_all_subjects`), search `root / cfg_name / "analysis"` first and fall back to `root / cfg_name / "governance" / ".doc" / "modules"` if present.
2. In `registry.py` `active_modules`: check both `config_dir / "analysis" / mid` and `config_dir / "governance" / ".doc" / "modules" / mid`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_patch8_layout.py -v`  
Expected: PASS.

---

### Task 8: Patch 8 — Unified `config.json`, `_generated/`, & Extended `ctxscribe migrate`

**Files:**
- Modify: `src/ctxscribe/registry.py`
- Modify: `src/ctxscribe/requirements.py`
- Modify: `src/ctxscribe/governance/engine.py`
- Modify: `src/ctxscribe/migrate.py`
- Test: `tests/test_patch8_layout.py`

**Interfaces:**
- Produces:
  - `.ctxscribe/config.json` (single source of truth for `modules` + `governance`)
  - `.ctxscribe/_generated/` (`_index.md`, `_routing-rules.md`, `requirements-bundle.md`)
  - Extended `migrate.migrate_project` upgrading `.requirement-router/` or Patch 6/7 `.ctxscribe/` layouts to Patch 8 (`config.json`, `analysis/`, `_generated/`, `AGENTS.md` pointers).

- [ ] **Step 1: Write failing test for `config.json`, `_generated/`, and full `migrate`**

Append to `tests/test_patch8_layout.py`:
```python
@pytest.mark.real_defaults
def test_new_project_uses_config_json_and_generated_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    monkeypatch.setattr(core, "APP_HOME", tmp_path / "home")
    monkeypatch.setattr(core, "REGISTRY_PATH", tmp_path / "home" / "projects.json")
    core.register_project("proj", "Proj", str(proj))

    assert (proj / ".ctxscribe" / "config.json").is_file()
    core.rebuild_index("proj")
    assert (proj / ".ctxscribe" / "_generated" / "_index.md").is_file()
    assert (proj / ".ctxscribe" / "_generated" / "_routing-rules.md").is_file()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_patch8_layout.py::test_new_project_uses_config_json_and_generated_dir -v`  
Expected: FAIL.

- [ ] **Step 3: Implement `config.json`, `_generated/`, and `migrate.py` Patch 8 upgrade**

1. In `registry.py`:
   - `CONFIG_FILE = "config.json"` (legacy `MODULES_NAME = "modules.json"`).
   - New projects write `config.json` (`{"schema_version": 2, "modules": [...], "governance": {"packs": []}}`).
   - `get_modules` / `add_modules` read `config.json` first, falling back to `modules.json` if `config.json` does not exist.
2. In `requirements.py`:
   - `rebuild_index`, `rebuild_routing_rules`, and `export_bundle` write to `root / cfg_name / "_generated"` when using Patch 8 layout (`config.json` present), keeping legacy paths when only `modules.json` exists.
3. In `governance/engine.py`:
   - Read/write `governance` metadata in `config.json` when present, falling back to `governance/governance.json`.
4. In `migrate.py`:
   - Extend `migrate_project` to:
     - Move `.requirement-router/` → `.ctxscribe/` if needed,
     - Merge `modules.json` + `governance/governance.json` → `config.json`,
     - Move `governance/.doc/modules/` → `analysis/`,
     - Move `_index.md` / `_routing-rules.md` / `export/requirements-bundle.md` → `_generated/`,
     - Sync `AGENTS.md` pointers.

- [ ] **Step 4: Run full test suite**

Run: `pytest -v`  
Expected: All tests pass!
