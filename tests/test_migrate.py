"""Tests for `ctxscribe migrate` (.requirement-router -> .ctxscribe)."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path

import pytest
from ctxscribe import cli, core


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
    assert (proj / ".ctxscribe" / "config.json").is_file()
    assert not (proj / ".ctxscribe" / "modules.json").exists()
    assert not (proj / ".requirement-router").exists()
    cfg = json.loads((proj / ".ctxscribe" / "config.json").read_text(encoding="utf-8"))
    assert cfg["modules"][0]["file"].startswith(".ctxscribe/")

    again = _run(["migrate"])
    assert again["status"] == "already_migrated"
