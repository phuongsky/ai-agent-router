"""Lean-layout behaviour: scaffolds are created on demand, never as per-module boilerplate."""

from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

from requirement_router import cli, core, registry, scan

pytestmark = pytest.mark.real_defaults


class LayoutTest(unittest.TestCase):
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
        return json.loads(out.getvalue())["data"]

    def test_new_project_is_seeded_with_general_only(self) -> None:
        data = json.loads(
            (self.project / ".ctxscribe" / "config.json").read_text(encoding="utf-8")
        )
        self.assertEqual([m["id"] for m in data["modules"]], ["general"])

    def test_domains_follow_content_not_registration(self) -> None:
        core.add_modules("shop", [
            {"id": "orders", "name": "Orders", "aliases": ["order"],
             "file": ".ctxscribe/requirements/orders/order-requirement.md"},
            {"id": "carts", "name": "Carts", "aliases": ["cart"],
             "file": ".ctxscribe/requirements/carts/cart-requirement.md"},
        ])
        self.run_cli(["governance", "init"])
        self.run_cli(["governance", "pack", "add", "investigation"])
        domains = self.project / ".ctxscribe/governance/.investigation/domains"
        self.assertEqual(sorted(p.name for p in domains.iterdir() if p.is_dir()), ["general"])

        # A recorded requirement activates the module on the next sync.
        req = self.project / ".ctxscribe/requirements/orders"
        req.mkdir(parents=True, exist_ok=True)
        (req / "order-requirement.md").write_text(
            "# Orders Requirements\n\n## REQ-ORD-0001: Totals\n", encoding="utf-8",
        )
        self.run_cli(["governance", "sync"])
        self.assertTrue((domains / "orders" / "context.md").is_file())
        self.assertFalse((domains / "carts").exists())

        # Analyses also activate a module, and --all-modules restores full scaffolding.
        ana = self.project / ".ctxscribe/governance/.doc/modules/carts"
        ana.mkdir(parents=True)
        (ana / "checkout-flow.md").write_text("# Checkout flow\n", encoding="utf-8")
        self.assertIn(
            "carts",
            [m["id"] for m in registry.active_modules(self.project, core.get_modules(
                core.get_project("shop")))],
        )
        self.run_cli(["governance", "sync", "--all-modules"])
        self.assertTrue((domains / "carts" / "context.md").is_file())

    def test_governance_init_is_lean(self) -> None:
        self.run_cli(["governance", "init"])
        gov = self.project / ".ctxscribe/governance"
        for stub in (".sleuth", ".dbs", ".doc", "scripts"):
            self.assertFalse((gov / stub).exists(), stub)
        rules = gov / "business-rules/rules"
        self.assertEqual([p.name for p in rules.iterdir()], ["core"])
        index = (gov / "business-rules/RULE-INDEX.md").read_text(encoding="utf-8")
        self.assertNotIn("rules/general/", index)
        files = [p for p in (self.project / ".ctxscribe").rglob("*") if p.is_file()]
        self.assertLess(len(files), 40, [p.name for p in files])

    def test_validate_has_no_dead_links_after_init(self) -> None:
        self.run_cli(["governance", "init"])
        self.run_cli(["governance", "pack", "add", "investigation"])
        res = self.run_cli(["governance", "validate"])
        self.assertTrue(res["ok"], res["issues"])
        self.assertEqual(res["warning_count"], 0, res["issues"])

    def test_scan_ignores_framework_layer_folders(self) -> None:
        dirs = [
            {"path": "app/Http", "role": "feature"},
            {"path": "app/Http/Controllers", "role": "controllers"},
            {"path": "src/services", "role": "feature"},
            {"path": "src/orders", "role": "feature"},
        ]
        mods = scan.infer_modules_from_scan(self.project, dirs, [])
        ids = [m["id"] for m in mods]
        self.assertNotIn("https", ids)
        self.assertNotIn("controllers", ids)
        self.assertNotIn("services", ids)
        self.assertIn("orders", ids)

    def test_active_modules_include_all(self) -> None:
        mods = [{"id": "general"}, {"id": "orders"}, {"id": "vip", "scaffold": True}]
        self.assertEqual(
            [m["id"] for m in registry.active_modules(self.project, mods)], ["general", "vip"],
        )
        self.assertEqual(len(registry.active_modules(self.project, mods, include_all=True)), 3)
