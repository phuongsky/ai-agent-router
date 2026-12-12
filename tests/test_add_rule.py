"""``ctxscribe governance add-rule`` creates template-based rules with sequential ids."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ctxscribe import cli, core, rules


class AddRuleTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.project = tmp / "demo-crm"
        self.project.mkdir()
        self._cwd = Path.cwd()
        self._patches = [
            mock.patch.object(core, "APP_HOME", tmp / "home"),
            mock.patch.object(core, "REGISTRY_PATH", tmp / "home" / "projects.json"),
            mock.patch.dict(os.environ, {"UTO_WORKSPACES": str(tmp)}, clear=False),
        ]
        for p in self._patches:
            p.start()
        self.run_cli(["register", "."])
        batch = tmp / "mods.json"
        batch.write_text(
            json.dumps([{
                "id": "orders",
                "name": "Orders",
                "file": ".ctxscribe/requirements/orders/orders-requirement.md",
                "aliases": ["order"],
            }]),
            encoding="utf-8",
        )
        self.run_cli(["add-modules", "--project", "demo-crm", "--modules-file", str(batch)])
        self.rules_dir = self.project / ".ctxscribe/governance/business-rules/rules"

    def tearDown(self) -> None:
        os.chdir(self._cwd)
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def run_cli(self, argv: list[str]) -> tuple[int, dict]:
        os.chdir(self.project)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = cli.main(argv)
        return rc, json.loads(out.getvalue().strip())

    def test_requires_initialized_governance(self) -> None:
        rc, payload = self.run_cli(["governance", "add-rule", "-m", "orders", "-t", "Approve big orders"])
        self.assertEqual(rc, 1)
        self.assertIn("governance init", payload["error"]["message"])

    def test_creates_sequential_rules_and_updates_index(self) -> None:
        self.run_cli(["governance", "init"])
        rc, first = self.run_cli(
            ["governance", "add-rule", "--module", "orders",
             "--title", "Orders above 10M need manager approval: always",
             "--description", "Large orders require sign-off.",
             "-c", "Never auto-approve above threshold", "--priority", "CRITICAL"],
        )
        self.assertEqual(rc, 0, first)
        data = first["data"]
        self.assertEqual(data["rule_id"], "BR-ORDERS-001")
        self.assertEqual(data["status"], "DRAFT")
        self.assertTrue(data["index_updated"])
        rule_dir = self.rules_dir / "orders" / "BR-ORDERS-001"
        yaml_text = (rule_dir / "rule.yaml").read_text(encoding="utf-8")
        self.assertIn("id: BR-ORDERS-001", yaml_text)
        self.assertIn('title: "Orders above 10M need manager approval: always"', yaml_text)
        self.assertIn("priority: CRITICAL", yaml_text)
        self.assertIn("- Never auto-approve above threshold", yaml_text)
        self.assertIn("BR-ORDERS-001-T01", (rule_dir / "rule.md").read_text(encoding="utf-8"))

        _, second = self.run_cli(["governance", "add-rule", "-m", "orders", "-t", "Refunds need a reason"])
        self.assertEqual(second["data"]["rule_id"], "BR-ORDERS-002")

        index = (self.project / ".ctxscribe/governance/business-rules/RULE-INDEX.md").read_text(encoding="utf-8")
        self.assertIn("BR-ORDERS-001", index)
        self.assertIn("BR-ORDERS-002", index)
        self.assertIn("**Total Active Rules:** 3", index)  # BR-CORE-001 + 2 new

        _, status = self.run_cli(["governance", "status"])
        by_id = {r["id"]: r for r in status["data"]["rules"]}
        self.assertEqual(by_id["BR-ORDERS-001"]["title"], "Orders above 10M need manager approval: always")
        self.assertEqual(by_id["BR-ORDERS-001"]["priority"], "CRITICAL")
        self.assertEqual(by_id["BR-ORDERS-002"]["status"], "DRAFT")

        _, validated = self.run_cli(["governance", "validate"])
        self.assertTrue(validated["data"]["ok"], validated)

    def test_dry_run_and_validation(self) -> None:
        self.run_cli(["governance", "init"])
        rc, dry = self.run_cli(["governance", "add-rule", "-m", "orders", "-t", "Dry run rule", "--dry-run"])
        self.assertEqual(rc, 0)
        self.assertTrue(dry["data"]["dry_run"])
        self.assertFalse((self.rules_dir / "orders").exists())

        rc, bad_module = self.run_cli(["governance", "add-rule", "-m", "ghost", "-t", "Some rule title"])
        self.assertEqual(rc, 1)
        self.assertIn("Unknown module", bad_module["error"]["message"])

        rc, _ = self.run_cli(["governance", "add-rule", "-m", "orders", "-t", "abc"])
        self.assertEqual(rc, 1)

        rc, core_rule = self.run_cli(["governance", "add-rule", "-m", "core", "-t", "Audit every login"])
        self.assertEqual(rc, 0)
        self.assertEqual(core_rule["data"]["rule_id"], "BR-CORE-002")

    def test_yaml_scalar_roundtrip(self) -> None:
        for text in ("Plain title here", 'Has "quotes" and: colon', "# hash start", "yes"):
            self.assertEqual(rules.yaml_unquote(rules.yaml_scalar(text)), text)


if __name__ == "__main__":
    unittest.main()
