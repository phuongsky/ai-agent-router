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


import contextlib
import io
import json
from pathlib import Path

import pytest
from ctxscribe import cli, core, registry


@pytest.mark.real_defaults
def test_new_project_uses_ctxscribe_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    proj = tmp_path / "newproj"
    proj.mkdir()
    monkeypatch.setattr(core, "APP_HOME", tmp_path / "home")
    monkeypatch.setattr(core, "REGISTRY_PATH", tmp_path / "home" / "projects.json")

    res = core.register_project("newproj", "NewProj", str(proj))
    assert (proj / ".ctxscribe" / "config.json").is_file()
    assert not (proj / ".requirement-router").exists()
    assert ".ctxscribe" in res["modules_file"]


@pytest.mark.real_defaults
def test_legacy_requirement_router_dir_has_read_write_fallback_and_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proj = tmp_path / "oldproj"
    legacy_dir = proj / ".requirement-router"
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "modules.json").write_text(
        json.dumps({"schema_version": 1, "modules": registry.default_modules(".requirement-router")["modules"]}),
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


def test_mcp_server_exposes_ctxscribe_and_legacy_tools() -> None:
    from ctxscribe import server

    assert server.mcp.name == "ctxscribe"
    assert hasattr(server, "ctxscribe_list_projects")
    assert hasattr(server, "arr_list_projects")
    assert hasattr(server, "ctxscribe_estimate_tokens")
    assert hasattr(server, "uto_estimate_tokens")
