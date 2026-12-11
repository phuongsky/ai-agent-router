"""``ctxscribe migrate``: .requirement-router/ -> .ctxscribe/ and the deprecated import shim."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

from ctxscribe import cli, core

pytestmark = pytest.mark.real_defaults

NEW, OLD = ".ctxscribe", ".requirement-router"


def _make_legacy(project: Path) -> None:
    """Turn a freshly generated tree into what a pre-2.3 install looked like."""
    os.replace(project / NEW, project / OLD)
    for path in sorted((project / OLD).rglob("*")):
        if not path.is_file() or path.suffix not in {".md", ".json", ".yaml"}:
            continue
        if path.name == ".arr-lock.json":
            continue
        text = path.read_text(encoding="utf-8")
        if NEW in text:
            path.write_text(text.replace(NEW, OLD), encoding="utf-8", newline="\n")
    for lock in (project / OLD).rglob(".arr-lock.json"):
        data = json.loads(lock.read_text(encoding="utf-8"))
        fixed = {}
        for key in data:
            legacy_key = key.replace(NEW, OLD)
            target = project / legacy_key
            fixed[legacy_key] = (
                hashlib.sha256(target.read_bytes()).hexdigest() if target.is_file() else data[key]
            )
        lock.write_text(json.dumps(fixed, indent=2, sort_keys=True), encoding="utf-8")
    gi = project / ".gitignore"
    if gi.is_file():
        gi.write_text(gi.read_text(encoding="utf-8").replace(NEW, OLD), encoding="utf-8")


class _ProjectCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.project = self.tmp / "shop"
        self.project.mkdir()
        self._cwd = Path.cwd()
        self._patches = [
            mock.patch.object(core, "APP_HOME", self.tmp / "home"),
            mock.patch.object(core, "REGISTRY_PATH", self.tmp / "home" / "projects.json"),
        ]
        for p in self._patches:
            p.start()
        core.register_project("shop", "Shop", str(self.project))

    def tearDown(self) -> None:
        os.chdir(self._cwd)
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def run_cli(self, argv: list[str]) -> dict:
        os.chdir(self.project)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            cli.main(argv)
        return json.loads(out.getvalue())


class MigrateTest(_ProjectCase):
    def _build_legacy_project(self) -> None:
        self.run_cli(["save", "--module", "general", "--title", "Birth date",
                      "--type", "ui", "--criteria", "Show dd/mm/yyyy"])
        self.run_cli(["governance", "init"])
        self.run_cli(["governance", "pack", "add", "investigation"])
        self.run_cli(["sync", "context", "--targets", "AGENTS.md"])
        _make_legacy(self.project)

    def test_legacy_project_is_blocked_until_migrated(self) -> None:
        self._build_legacy_project()
        res = self.run_cli(["list-modules"])
        self.assertFalse(res["success"])
        self.assertEqual(res["error"]["code"], "MIGRATION_REQUIRED")
        self.assertIn("ctxscribe migrate", res["error"]["message"])

    def test_dry_run_changes_nothing(self) -> None:
        self._build_legacy_project()
        res = self.run_cli(["migrate", "--dry-run"])
        self.assertTrue(res["success"], res)
        self.assertEqual(res["data"]["status"], "dry_run")
        self.assertTrue((self.project / OLD).is_dir())
        self.assertFalse((self.project / NEW).exists())

    def test_migrate_moves_and_refreshes_everything(self) -> None:
        self._build_legacy_project()
        res = self.run_cli(["migrate"])
        self.assertTrue(res["success"], res)
        self.assertEqual(res["data"]["status"], "migrated")
        self.assertTrue((self.project / NEW).is_dir())
        self.assertFalse((self.project / OLD).exists())

        modules = (self.project / NEW / "modules.json").read_text(encoding="utf-8")
        self.assertNotIn(OLD, modules)
        saved = (self.project / NEW / "requirements/general/general-requirement.md").read_text(
            encoding="utf-8")
        self.assertIn("## REQ-GEN-0001", saved)

        # Unmodified generated files were refreshed (templates now say .ctxscribe), none skipped.
        gov_readme = (self.project / NEW / "governance/AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(NEW, gov_readme)
        self.assertNotIn(OLD, gov_readme)
        agents = (self.project / ".agent" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn(OLD, agents)
        gitignore = (self.project / ".gitignore").read_text(encoding="utf-8")
        self.assertNotIn(OLD, gitignore)

        leftovers = [
            str(f.relative_to(self.project))
            for f in (self.project / NEW).rglob("*")
            if f.is_file() and f.suffix in {".md", ".json", ".yaml"}
            and OLD in f.read_text(encoding="utf-8")
        ]
        self.assertEqual(leftovers, [])

        status = self.run_cli(["governance", "status"])
        self.assertTrue(status["success"], status)
        self.assertEqual(status["data"]["skipped_modified_count"], 0)
        val = self.run_cli(["governance", "validate"])
        self.assertTrue(val["data"]["ok"], val["data"]["issues"])

        again = self.run_cli(["migrate"])
        self.assertEqual(again["data"]["status"], "already_migrated")

    def test_user_edited_seed_files_survive_migration(self) -> None:
        self._build_legacy_project()
        ctx = self.project / OLD / "governance/.investigation/domains/general/context.md"
        ctx.write_text("# My notes\nKeep me.\n", encoding="utf-8")
        res = self.run_cli(["migrate"])
        self.assertTrue(res["success"], res)
        kept = self.project / NEW / "governance/.investigation/domains/general/context.md"
        self.assertIn("Keep me.", kept.read_text(encoding="utf-8"))

    def test_both_directories_present_is_an_error(self) -> None:
        self._build_legacy_project()
        (self.project / NEW).mkdir()
        res = self.run_cli(["migrate"])
        self.assertFalse(res["success"])
        self.assertIn("Both", res["error"]["message"])


class ShimTest(unittest.TestCase):
    def test_old_import_name_resolves_to_new_modules(self) -> None:
        code = (
            "import warnings; warnings.simplefilter('ignore');"
            "import requirement_router.core as a, ctxscribe.core as b;"
            "from requirement_router.governance import engine as e;"
            "import ctxscribe.governance.engine as f;"
            "print(a is b, e is f)"
        )
        src = str(Path(__file__).resolve().parents[1] / "src")
        out = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True,
            env={**os.environ, "PYTHONPATH": src}, check=True,
        )
        self.assertEqual(out.stdout.strip(), "True True")


class AnalysisLayoutMigrationTest(_ProjectCase):
    """``governance/.doc/modules`` -> ``analysis`` on a project that already uses ``.ctxscribe/``."""

    def _project_with_analysis(self) -> Path:
        (self.project / "src").mkdir()
        (self.project / "src" / "menu.py").write_text("print('menu')\n", encoding="utf-8")
        body = self.tmp / "body.md"
        body.write_text("## TL;DR\nMenu X reads items from the DB.\n\n## Flow\nstep 1\n", encoding="utf-8")
        self.run_cli(["governance", "init"])
        self.run_cli(["governance", "pack", "add", "investigation"])
        res = self.run_cli([
            "analysis", "save", "--module", "general", "--subject", "menu-x", "--title", "Menu X",
            "--source", "src/menu.py", "--body-file", str(body),
        ])
        self.assertTrue(res["success"], res)
        return self.project / NEW / "analysis" / "general" / "menu-x.md"

    def test_fresh_layout_has_no_doc_folder(self) -> None:
        saved = self._project_with_analysis()
        self.assertTrue(saved.is_file())
        gov = self.project / NEW / "governance"
        self.assertFalse((gov / ".doc").exists())
        self.assertFalse((gov / ".investigation" / "domains" / "_modules.md").exists())

    def test_old_analysis_location_is_migrated(self) -> None:
        saved = self._project_with_analysis()
        base = self.project / NEW
        old_dir = base / "governance" / ".doc"
        old_dir.mkdir(parents=True)
        (old_dir / "README.md").write_text("# stub\n", encoding="utf-8")
        os.replace(base / "analysis", old_dir / "modules")
        modules_md = base / "governance/.investigation/domains/_modules.md"
        modules_md.write_text("# Domains\n", encoding="utf-8")

        blocked = self.run_cli(["analysis", "list"])
        self.assertFalse(blocked["success"])
        self.assertEqual(blocked["error"]["code"], "MIGRATION_REQUIRED")

        dry = self.run_cli(["migrate", "--dry-run"])
        self.assertTrue(dry["success"], dry)
        self.assertTrue((old_dir / "modules").is_dir())

        res = self.run_cli(["migrate"])
        self.assertTrue(res["success"], res)
        self.assertTrue(saved.is_file())
        self.assertFalse(old_dir.exists())
        self.assertFalse(modules_md.exists())

        found = self.run_cli(["analysis", "find", "--query", "menu x", "--module", "general"])
        self.assertTrue(found["success"], found)
        self.assertEqual(self.run_cli(["governance", "status"])["data"]["skipped_modified_count"], 0)
        self.assertEqual(self.run_cli(["migrate"])["data"]["status"], "already_migrated")
