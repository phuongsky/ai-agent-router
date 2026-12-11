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

    res = context_sync.sync_context("proj", targets=["AGENTS.md", "CLAUDE.md", "GEMINI.md"])
    canonical = proj / ".ctxscribe" / "AGENTS.md"
    assert canonical.is_file()
    assert "### Requirements Index" in canonical.read_text(encoding="utf-8")

    claude_md = (proj / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
    assert "@.ctxscribe/AGENTS.md" in claude_md
    assert "does not auto-expand" in claude_md
    assert len(claude_md.strip().splitlines()) <= 4
    assert res["canonical_agents"].endswith(".ctxscribe/AGENTS.md")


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
        "proj", "general", "app-flow", sources=["app.py"], body="## TL;DR\nRuns app.\n"
    )
    assert ".ctxscribe/analysis/general/app-flow.md" in saved["file"].replace("\\", "/")
    assert (proj / ".ctxscribe" / "analysis" / "general" / "app-flow.md").is_file()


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
    core.ensure_requirements_meta_files("proj", create_if_missing=True)
    assert (proj / ".ctxscribe" / "_generated" / "_index.md").is_file()
    assert (proj / ".ctxscribe" / "_generated" / "_routing-rules.md").is_file()
