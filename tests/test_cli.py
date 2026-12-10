from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from requirement_router import cli, core  # noqa: E402


class CliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.app_home = self.tmp_path / "arr_home"
        self.registry_path = self.app_home / "projects.json"
        self.project_dir = self.tmp_path / "demo-crm"
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self.uto_data_dir = self.tmp_path / "uto_data"
        self.uto_gen_dir = self.tmp_path / "uto_generated"
        self.outside_dir = self.tmp_path / "outside"
        self.outside_dir.mkdir(parents=True, exist_ok=True)
        self._orig_cwd = Path.cwd()

        self._patches = [
            mock.patch.object(core, "APP_HOME", self.app_home),
            mock.patch.object(core, "REGISTRY_PATH", self.registry_path),
            mock.patch.dict(
                os.environ,
                {
                    "UTO_DATA_DIR": str(self.uto_data_dir),
                    "UTO_GENERATED_DIR": str(self.uto_gen_dir),
                    "UTO_WORKSPACES": str(self.tmp_path),
                },
                clear=False,
            ),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self) -> None:
        os.chdir(self._orig_cwd)
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def run_cli(self, argv: list[str], cwd: Path | None = None) -> tuple[int, dict, str]:
        if cwd is not None:
            os.chdir(cwd)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = cli.main(argv)
        raw_out = stdout.getvalue().strip()
        payload = json.loads(raw_out)
        return rc, payload, stderr.getvalue()

    def test_cli_envelope(self) -> None:
        ok = cli.cli_envelope(True, {"x": 1})
        self.assertEqual(ok, {"success": True, "data": {"x": 1}, "error": None})

        err = cli.cli_envelope(False, {"ignored": True}, code="PROJECT_NOT_FOUND", message="missing")
        self.assertEqual(
            err,
            {
                "success": False,
                "data": None,
                "error": {"code": "PROJECT_NOT_FOUND", "message": "missing"},
            },
        )

    def test_parse_list_arg(self) -> None:
        self.assertEqual(cli.parse_list_arg(None), [])
        self.assertEqual(cli.parse_list_arg(""), [])
        self.assertEqual(cli.parse_list_arg('["a", "b"]'), ["a", "b"])
        self.assertEqual(cli.parse_list_arg('["Given A, do B", "Then C"]'), ["Given A, do B", "Then C"])
        self.assertEqual(
            cli.parse_list_arg('["Given A, do B", "Then C"]', allow_comma=True),
            ["Given A, do B", "Then C"],
        )
        self.assertEqual(cli.parse_list_arg("a; b; "), ["a", "b"])
        self.assertEqual(cli.parse_list_arg("Given X, do Y"), ["Given X, do Y"])
        self.assertEqual(cli.parse_list_arg("a, b"), ["a, b"])
        self.assertEqual(cli.parse_list_arg("a, b", allow_comma=True), ["a", "b"])
        self.assertEqual(cli.parse_list_arg(["first", "second"]), ["first", "second"])
        self.assertEqual(cli.parse_list_arg(['["a", "b"]', "c; d"]), ["a", "b", "c", "d"])
        self.assertEqual(cli.parse_list_arg("a, 1; b, 2"), ["a, 1", "b, 2"])
        self.assertEqual(cli.parse_list_arg("a, 1; b, 2", allow_comma=True), ["a, 1", "b, 2"])

    def test_register_cwd_and_explicit_flags(self) -> None:
        rc, payload, stderr = self.run_cli(["register", "."], cwd=self.project_dir)
        self.assertEqual(rc, 0)
        self.assertEqual(stderr, "")
        self.assertTrue(payload["success"])
        self.assertIsNone(payload["error"])
        self.assertEqual(payload["data"]["project_id"], "demo-crm")
        self.assertTrue(payload["data"]["created_config"])

        other = self.tmp_path / "Billing App"
        other.mkdir()
        rc2, payload2, _ = self.run_cli(
            ["register", "--path", str(other), "--id", "billing", "--name", "Billing"]
        )
        self.assertEqual(rc2, 0)
        self.assertTrue(payload2["success"])
        self.assertEqual(payload2["data"]["project_id"], "billing")
        self.assertEqual(payload2["data"]["name"], "Billing")
        self.assertTrue(payload2["data"]["created_config"])

        rc3, payload3, _ = self.run_cli(["register", "--path", str(other), "--id", "billing"])
        self.assertEqual(rc3, 0)
        self.assertFalse(payload3["data"]["created_config"])

    def test_register_auto_scans_and_adds_modules(self) -> None:
        hotel_dir = self.tmp_path / "hotel-app"
        models_dir = hotel_dir / "backend" / "Models"
        models_dir.mkdir(parents=True)
        (models_dir / "Booking.cs").write_text("class Booking {}", encoding="utf-8")
        (models_dir / "Room.cs").write_text("class Room {}", encoding="utf-8")

        rc, payload, stderr = self.run_cli(["register", "."], cwd=hotel_dir)
        self.assertEqual(rc, 0)
        self.assertEqual(stderr, "")
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["project_id"], "hotel-app")
        self.assertTrue(payload["data"]["scan"]["scanned"])
        self.assertIn("bookings", payload["data"]["scan"]["added_modules"])
        self.assertIn("rooms", payload["data"]["scan"]["added_modules"])

        # Verify modules are present in list-modules
        rc_list, payload_list, _ = self.run_cli(["list-modules", "--project", "hotel-app"])
        self.assertEqual(rc_list, 0)
        module_ids = [m["id"] for m in payload_list["data"]["modules"]]
        self.assertIn("bookings", module_ids)
        self.assertIn("rooms", module_ids)

        # Verify new_modules.json exists inside .requirement-router
        self.assertTrue((hotel_dir / ".requirement-router" / "new_modules.json").is_file())

    def test_list_projects_and_alias(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)
        for cmd in ("list-projects", "list"):
            rc, payload, stderr = self.run_cli([cmd])
            self.assertEqual(rc, 0)
            self.assertEqual(stderr, "")
            self.assertTrue(payload["success"])
            self.assertEqual(payload["data"]["registry"], str(self.registry_path))
            projects = payload["data"]["projects"]
            self.assertEqual(len(projects), 1)
            self.assertEqual(projects[0]["id"], "demo-crm")
            self.assertTrue(projects[0]["exists"])
            self.assertTrue(projects[0]["enabled"])
            self.assertEqual(Path(projects[0]["root"]), self.project_dir.resolve())

    def test_list_modules_auto_detect_and_alias(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)
        nested = self.project_dir / "src" / "app"
        nested.mkdir(parents=True)

        rc, payload, _ = self.run_cli(["list-modules"], cwd=nested)
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["project_id"], "demo-crm")
        module_ids = [m["id"] for m in payload["data"]["modules"]]
        self.assertIn("students", module_ids)

        rc2, payload2, _ = self.run_cli(["modules", "--project", "demo-crm"], cwd=self.outside_dir)
        self.assertEqual(rc2, 0)
        self.assertEqual(payload2["data"]["project_id"], "demo-crm")

    def test_classify_request_and_text(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)

        rc, payload, _ = self.run_cli(
            ["classify", "--request", "Student roster: add date of birth column"],
            cwd=self.project_dir,
        )
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["status"], "classified")
        self.assertEqual(payload["data"]["module"], "students")

        rc2, payload2, _ = self.run_cli(
            [
                "classify",
                "--project",
                "demo-crm",
                "--text",
                "Add phone field",
                "--module",
                "teachers",
                "--type",
                "feature",
            ],
            cwd=self.outside_dir,
        )
        self.assertEqual(rc2, 0)
        self.assertEqual(payload2["data"]["status"], "classified")
        self.assertEqual(payload2["data"]["module"], "teachers")

    def test_save_multiple_criteria_and_related(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)

        rc, payload, _ = self.run_cli(
            [
                "save",
                "--module",
                "students",
                "--title",
                "Add date of birth column",
                "--request",
                "Student roster: add date of birth column",
                "--description",
                "Display date of birth in the table.",
                "--type",
                "ui",
                "--criteria",
                "Display date of birth",
                "--criteria",
                "Format dd/MM/yyyy",
                "--related",
                "teachers,permissions",
            ],
            cwd=self.project_dir,
        )
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["status"], "saved")
        self.assertEqual(payload["data"]["requirement_id"], "REQ-STU-0001")

        saved_text = Path(payload["data"]["file"]).read_text(encoding="utf-8")
        self.assertIn("- [ ] Display date of birth", saved_text)
        self.assertIn("- [ ] Format dd/MM/yyyy", saved_text)
        self.assertIn("teachers, permissions", saved_text)

        # Also verify JSON array criteria and omitted --request defaulting to title
        rc2, payload2, _ = self.run_cli(
            [
                "save",
                "--module",
                "teachers",
                "--title",
                "Export teacher roster to CSV",
                "--criteria",
                '["Download CSV file", "Include active teachers only"]',
            ],
            cwd=self.project_dir,
        )
        self.assertEqual(rc2, 0)
        self.assertEqual(payload2["data"]["status"], "saved")
        saved_teacher = Path(payload2["data"]["file"]).read_text(encoding="utf-8")
        self.assertIn("- [ ] Download CSV file", saved_teacher)
        self.assertIn("- [ ] Include active teachers only", saved_teacher)

    def test_save_preserves_commas_in_criteria(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)

        rc, payload, _ = self.run_cli(
            [
                "save",
                "--module",
                "students",
                "--title",
                "Validate student email format",
                "--criteria",
                "Given X, do Y",
                "--criteria",
                '["Given A, do B", "When C, return 200"]',
                "--related",
                "teachers,permissions",
            ],
            cwd=self.project_dir,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(payload["data"]["status"], "saved")
        saved_text = Path(payload["data"]["file"]).read_text(encoding="utf-8")
        self.assertIn("- [ ] Given X, do Y", saved_text)
        self.assertIn("- [ ] Given A, do B", saved_text)
        self.assertIn("- [ ] When C, return 200", saved_text)
        self.assertIn("teachers, permissions", saved_text)

    def test_search_and_limit(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)
        self.run_cli(
            [
                "save",
                "--module",
                "students",
                "--title",
                "Add birth date column",
                "--request",
                "Student roster: add date of birth column",
            ],
            cwd=self.project_dir,
        )

        rc, payload, _ = self.run_cli(
            ["search", "--query", "birth date", "--limit", "5"],
            cwd=self.project_dir,
        )
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertGreaterEqual(len(payload["data"]["results"]), 1)

    def test_json_flag_top_level_and_subcommand(self) -> None:
        rc1, payload1, _ = self.run_cli(["--json", "register", "."], cwd=self.project_dir)
        self.assertEqual(rc1, 0)
        self.assertTrue(payload1["success"])

        rc2, payload2, _ = self.run_cli(["list-projects", "--json"])
        self.assertEqual(rc2, 0)
        self.assertTrue(payload2["success"])

        rc3, payload3, _ = self.run_cli(["--json", "list-modules", "--json"], cwd=self.project_dir)
        self.assertEqual(rc3, 0)
        self.assertTrue(payload3["success"])

    def test_error_envelopes_and_exit_code_1(self) -> None:
        # Missing subcommand -> INVALID_ARGUMENT
        rc, payload, stderr = self.run_cli([])
        self.assertEqual(rc, 1)
        self.assertEqual(stderr, "")
        self.assertFalse(payload["success"])
        self.assertIsNone(payload["data"])
        self.assertEqual(payload["error"]["code"], "INVALID_ARGUMENT")

        # Unknown subcommand -> INVALID_ARGUMENT
        rc, payload, stderr = self.run_cli(["unknown-cmd"])
        self.assertEqual(rc, 1)
        self.assertEqual(stderr, "")
        self.assertFalse(payload["success"])
        self.assertIsNone(payload["data"])
        self.assertEqual(payload["error"]["code"], "INVALID_ARGUMENT")

        # Missing required flag -> INVALID_ARGUMENT
        rc, payload, stderr = self.run_cli(["save", "--module", "students"])
        self.assertEqual(rc, 1)
        self.assertEqual(stderr, "")
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "INVALID_ARGUMENT")

        # Unresolved project when CWD is outside registered projects -> PROJECT_UNRESOLVED
        rc, payload, _ = self.run_cli(["list-modules"], cwd=self.outside_dir)
        self.assertEqual(rc, 1)
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "PROJECT_UNRESOLVED")

        # Non-existent project -> PROJECT_NOT_FOUND
        rc, payload, _ = self.run_cli(["list-modules", "--project", "missing-proj"])
        self.assertEqual(rc, 1)
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "PROJECT_NOT_FOUND")

        # Empty or whitespace --project -> PROJECT_UNRESOLVED (even inside a registered project)
        self.run_cli(["register", "."], cwd=self.project_dir)
        for empty_proj in ("", "   "):
            rc, payload, _ = self.run_cli(["list-modules", "--project", empty_proj], cwd=self.project_dir)
            self.assertEqual(rc, 1)
            self.assertFalse(payload["success"])
            self.assertEqual(payload["error"]["code"], "PROJECT_UNRESOLVED")

        # Unsafe path -> UNSAFE_PATH
        modules_path = self.project_dir / ".requirement-router" / "modules.json"
        modules_data = json.loads(modules_path.read_text(encoding="utf-8"))
        modules_data["modules"][0]["file"] = "../../outside.md"
        modules_path.write_text(json.dumps(modules_data), encoding="utf-8")
        rc, payload, _ = self.run_cli(["list-modules", "--project", "demo-crm"])
        self.assertEqual(rc, 1)
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "UNSAFE_PATH")

        # Invalid configuration -> INVALID_CONFIGURATION
        modules_path.write_text("{bad json", encoding="utf-8")
        rc, payload, _ = self.run_cli(["list-modules", "--project", "demo-crm"])
        self.assertEqual(rc, 1)
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "INVALID_CONFIGURATION")

        # Empty request -> ROUTER_ERROR
        rc, payload, _ = self.run_cli(
            ["classify", "--project", "demo-crm", "--request", "   "]
        )
        self.assertEqual(rc, 1)
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "ROUTER_ERROR")

        # Invalid integer argument for --limit -> INVALID_ARGUMENT
        rc, payload, stderr = self.run_cli(["search", "--query", "x", "--limit", "abc"])
        self.assertEqual(rc, 1)
        self.assertEqual(stderr, "")
        self.assertFalse(payload["success"])
        self.assertIsNone(payload["data"])
        self.assertEqual(payload["error"]["code"], "INVALID_ARGUMENT")

        # Unknown flag -> INVALID_ARGUMENT
        rc, payload, stderr = self.run_cli(["list-projects", "--unknown"])
        self.assertEqual(rc, 1)
        self.assertEqual(stderr, "")
        self.assertFalse(payload["success"])
        self.assertIsNone(payload["data"])
        self.assertEqual(payload["error"]["code"], "INVALID_ARGUMENT")

        # Registering a nonexistent path -> ROUTER_ERROR
        nonexistent_path = str(self.tmp_path / "nonexistent" / "path")
        rc, payload, stderr = self.run_cli(["register", "--path", nonexistent_path])
        self.assertEqual(rc, 1)
        self.assertEqual(stderr, "")
        self.assertFalse(payload["success"])
        self.assertIsNone(payload["data"])
        self.assertEqual(payload["error"]["code"], "ROUTER_ERROR")

    def test_scan_cli(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)
        (self.project_dir / "package.json").write_text("{}", encoding="utf-8")
        (self.project_dir / "src").mkdir(parents=True, exist_ok=True)
        (self.project_dir / "src" / "index.ts").write_text("// entry", encoding="utf-8")

        rc, payload, stderr = self.run_cli(["scan"], cwd=self.project_dir)
        self.assertEqual(rc, 0)
        self.assertEqual(stderr, "")
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["project_id"], "demo-crm")
        manifest_paths = [m["path"] for m in payload["data"]["manifests"]]
        self.assertIn("package.json", manifest_paths)
        top_paths = [d["path"] for d in payload["data"]["top_dirs"]]
        self.assertIn("src", top_paths)

        # Scan with explicit project and limit options
        rc, payload, _ = self.run_cli(
            ["scan", "--project", "demo-crm", "--max-depth", "2", "--max-entries", "50"]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])

        # Scan nonexistent project -> PROJECT_NOT_FOUND
        rc, payload, _ = self.run_cli(["scan", "--project", "nonexistent-project"])
        self.assertEqual(rc, 1)
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "PROJECT_NOT_FOUND")

        # Scan outside without registered project -> PROJECT_UNRESOLVED
        rc, payload, _ = self.run_cli(["scan"], cwd=self.outside_dir)
        self.assertEqual(rc, 1)
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "PROJECT_UNRESOLVED")

    def test_add_modules_cli(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)

        modules_to_add = [
            {
                "id": "payments",
                "name": "Payments Module",
                "file": ".requirement-router/requirements/payments/payments-requirement.md",
                "aliases": ["billing", "checkout"],
            }
        ]
        batch_file = self.tmp_path / "new_modules.json"
        batch_file.write_text(json.dumps(modules_to_add), encoding="utf-8")

        # Dry-run
        rc, payload, stderr = self.run_cli(
            ["add-modules", "--project", "demo-crm", "--modules-file", str(batch_file), "--dry-run"]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(stderr, "")
        self.assertTrue(payload["success"])
        self.assertTrue(payload["data"]["dry_run"])
        self.assertEqual(payload["data"]["added"], ["payments"])

        # Verify not yet actually registered
        rc_list, payload_list, _ = self.run_cli(["list-modules", "--project", "demo-crm"])
        self.assertEqual(rc_list, 0)
        module_ids = [m["id"] for m in payload_list["data"]["modules"]]
        self.assertNotIn("payments", module_ids)

        # Real addition
        rc, payload, stderr = self.run_cli(
            ["add-modules", "--project", "demo-crm", "--modules-file", str(batch_file)]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertFalse(payload["data"]["dry_run"])
        self.assertEqual(payload["data"]["added"], ["payments"])

        # Verify registered now
        rc_list, payload_list, _ = self.run_cli(["list-modules", "--project", "demo-crm"])
        self.assertEqual(rc_list, 0)
        module_ids = [m["id"] for m in payload_list["data"]["modules"]]
        self.assertIn("payments", module_ids)

        # Stdin support ("-")
        more_modules = [
            {
                "id": "inventory",
                "name": "Inventory",
                "file": ".requirement-router/requirements/inventory/inventory-requirement.md",
                "aliases": ["stock", "warehouse"],
            }
        ]
        with mock.patch("sys.stdin", io.StringIO(json.dumps(more_modules))):
            rc, payload, _ = self.run_cli(
                ["add-modules", "--project", "demo-crm", "--modules-file", "-"]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(payload["success"])
            self.assertEqual(payload["data"]["added"], ["inventory"])

        # Alias conflict handled in rejected list with success: True
        conflict_module = [
            {
                "id": "new-billing",
                "name": "New Billing",
                "file": ".requirement-router/requirements/new-billing/requirement.md",
                "aliases": ["billing"],  # conflicts with payments
            }
        ]
        conflict_file = self.tmp_path / "conflict.json"
        conflict_file.write_text(json.dumps(conflict_module), encoding="utf-8")
        rc, payload, _ = self.run_cli(
            ["add-modules", "--project", "demo-crm", "--modules-file", str(conflict_file)]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertEqual(len(payload["data"]["rejected"]), 1)
        self.assertEqual(payload["data"]["rejected"][0]["code"], "ALIAS_CONFLICT")

        # When new_modules.json is missing, error message points to .requirement-router/new_modules.json
        rc, payload, _ = self.run_cli(
            ["add-modules", "--project", "demo-crm", "--modules-file", "missing_modules.json"]
        )
        self.assertEqual(rc, 1)
        self.assertFalse(payload["success"])
        expected_missing = str(self.project_dir / ".requirement-router" / "missing_modules.json")
        self.assertIn(expected_missing, payload["error"]["message"])

        # Auto-discovery of new_modules.json inside .requirement-router
        auto_file = self.project_dir / ".requirement-router" / "new_modules.json"
        auto_file.write_text(
            json.dumps([{"id": "bookings", "name": "Bookings", "file": ".requirement-router/requirements/bookings/b.md", "aliases": ["bookings"]}]),
            encoding="utf-8",
        )
        rc, payload, _ = self.run_cli(
            ["add-modules", "--project", "demo-crm"]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["added"], ["bookings"])

    def test_sync_and_export_cli(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)

        # 1. sync status
        rc, payload, _ = self.run_cli(["sync", "status", "--project", "demo-crm"])
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["project_id"], "demo-crm")
        self.assertIn("files", payload["data"])
        self.assertIn("duplicate_ids", payload["data"])

        # 2. sync context dry-run and actual
        rc, payload, _ = self.run_cli(["sync", "context", "--project", "demo-crm", "--dry-run"])
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertTrue(payload["data"]["dry_run"])

        rc, payload, _ = self.run_cli(["sync", "context", "--project", "demo-crm"])
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertFalse(payload["data"]["dry_run"])
        self.assertTrue((self.project_dir / ".agent" / "AGENTS.md").is_file())

        # 3. export dry-run and actual
        rc, payload, _ = self.run_cli(["export", "--project", "demo-crm", "--dry-run"])
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertTrue(payload["data"]["dry_run"])

        rc, payload, _ = self.run_cli(["export", "--project", "demo-crm"])
        self.assertEqual(rc, 0)
        self.assertTrue(payload["success"])
        self.assertFalse(payload["data"]["dry_run"])
        self.assertTrue((self.project_dir / ".requirement-router" / "export" / "requirements-bundle.md").is_file())

    def test_plan_cli(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)
        self.run_cli(
            [
                "save",
                "--module",
                "students",
                "--title",
                "Add birth date column",
                "--request",
                "Student roster: add date of birth column",
                "--criteria",
                "Display birth date",
            ],
            cwd=self.project_dir,
        )

        # arr plan --module students
        rc1, payload1, _ = self.run_cli(["plan", "--module", "students"], cwd=self.project_dir)
        self.assertEqual(rc1, 0)
        self.assertTrue(payload1["success"])
        self.assertEqual(payload1["data"]["module"], "students")
        plan_file = Path(payload1["data"]["file"])
        self.assertTrue(plan_file.is_file())
        # Both the requirement listing file AND the analysis plan must exist
        req_file = self.project_dir / ".requirement-router" / "requirements" / "students" / "student-requirement.md"
        self.assertTrue(req_file.is_file(), "Requirement listing file must exist alongside the analysis plan")
        self.assertIn("requirement_file", payload1["data"])
        self.assertEqual(Path(payload1["data"]["requirement_file"]).name, "student-requirement.md")

        # arr plan --all
        rc2, payload2, _ = self.run_cli(["plan", "--all"], cwd=self.project_dir)
        self.assertEqual(rc2, 0)
        self.assertTrue(payload2["success"])
        self.assertGreaterEqual(len(payload2["data"]["plans"]), 1)

    def test_governance_cli(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)

        # Verify register output provides governance hint
        rc_reg, payload_reg, _ = self.run_cli(["register", "."], cwd=self.project_dir)
        self.assertEqual(rc_reg, 0)
        self.assertIn("governance_hint", payload_reg["data"])

        # arr governance init
        rc1, payload1, _ = self.run_cli(["governance", "init"], cwd=self.project_dir)
        self.assertEqual(rc1, 0)
        self.assertTrue(payload1["success"])
        self.assertEqual(payload1["data"]["status"], "initialized")
        gov_dir = self.project_dir / ".requirement-router" / "governance"
        self.assertTrue((gov_dir / ".sleuth").is_dir())
        self.assertTrue((gov_dir / ".doc").is_dir())
        self.assertTrue((gov_dir / ".dbs").is_dir())
        self.assertTrue((gov_dir / "business-rules" / "rules" / "students").is_dir())

        # arr governance status
        rc2, payload2, _ = self.run_cli(["governance", "status"], cwd=self.project_dir)
        self.assertEqual(rc2, 0)
        self.assertTrue(payload2["success"])
        self.assertTrue(payload2["data"]["initialized"])
        self.assertTrue(any(p["id"] == "_base" for p in payload2["data"]["packs"]))

        # arr governance pack list
        rc3, payload3, _ = self.run_cli(["governance", "pack", "list"], cwd=self.project_dir)
        self.assertEqual(rc3, 0)
        self.assertTrue(payload3["success"])
        self.assertTrue(any(p["id"] == "investigation" for p in payload3["data"]["available_packs"]))

    def test_index_cli(self) -> None:
        self.run_cli(["register", "."], cwd=self.project_dir)
        # 1. Calling arr index generates both meta files
        rc1, payload1, _ = self.run_cli(["index"], cwd=self.project_dir)
        self.assertEqual(rc1, 0)
        self.assertTrue(payload1["success"])
        self.assertEqual(payload1["data"]["status"], "generated")
        req_dir = self.project_dir / ".requirement-router" / "requirements"
        self.assertTrue((req_dir / "_index.md").is_file())
        self.assertTrue((req_dir / "_routing-rules.md").is_file())

        # 2. Saving a requirement updates the index automatically
        self.run_cli(
            [
                "save",
                "--module",
                "students",
                "--title",
                "Add student email",
                "--request",
                "Student roster: add email column",
            ],
            cwd=self.project_dir,
        )
        index_content = (req_dir / "_index.md").read_text(encoding="utf-8")
        self.assertIn("Add student email", index_content)
        self.assertIn("REQ-STU-0001", index_content)

    def test_token_cli(self) -> None:
        sample = self.project_dir / "StudentService.cs"
        sample.write_text("public class StudentService {\n  public void Assign() {}\n}\n", encoding="utf-8")
        (self.project_dir / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")

        rc1, p1, _ = self.run_cli(["token", "estimate", "--text", "12345"])
        self.assertEqual(rc1, 0)
        self.assertEqual(p1["data"]["estimated_tokens"], 2)

        rc2, p2, _ = self.run_cli(["token", "estimate", str(sample)])
        self.assertEqual(rc2, 0)
        self.assertGreater(p2["data"]["estimated_tokens"], 0)

        rc3, p3, _ = self.run_cli(
            ["token", "optimize", "--text", "INFO ok\nINFO ok\nERROR bad", "--project", "demo-crm"],
        )
        self.assertEqual(rc3, 0)
        self.assertIn("ERROR bad", p3["data"]["optimized_output"])
        self.assertEqual(p3["data"]["optimized_output"].splitlines().count("INFO ok"), 1)

        rc4, p4, _ = self.run_cli(
            ["token", "search", "--query", "Assign", "--workspace", str(self.project_dir)],
        )
        self.assertEqual(rc4, 0)
        self.assertEqual(p4["data"]["matches_found"], 1)

        rc5, p5, _ = self.run_cli(["token", "inventory", "--workspace", str(self.project_dir)])
        self.assertEqual(rc5, 0)
        self.assertEqual(p5["data"]["files_scanned"], 2)

        rc6, p6, _ = self.run_cli(["token", "audit", "--workspace", str(self.project_dir)])
        self.assertEqual(rc6, 0)
        self.assertEqual(p6["data"]["protected_files_count"], 1)

        rc7, p7, _ = self.run_cli(["token", "memory", "--project", "demo-crm"])
        self.assertEqual(rc7, 0)
        self.assertEqual(p7["data"]["count"], 0)

        rc8, p8, _ = self.run_cli(["uto", "stats", "--days", "30"])
        self.assertEqual(rc8, 0)
        self.assertGreaterEqual(p8["data"]["calls"], 2)

        rc9, p9, _ = self.run_cli(["token", "doctor", "--workspace", str(self.project_dir)])
        self.assertEqual(rc9, 0)
        self.assertEqual(p9["data"]["status"], "ok")

        # Permission denied on UTO_WORKSPACES violation -> JSON envelope with PERMISSION_DENIED
        with mock.patch.dict(os.environ, {"UTO_WORKSPACES": str(self.project_dir)}):
            rc_err, p_err, _ = self.run_cli(
                ["token", "search", "--query", "Assign", "--workspace", str(self.outside_dir)],
            )
            self.assertEqual(rc_err, 1)
            self.assertFalse(p_err["success"])
            self.assertEqual(p_err["error"]["code"], "PERMISSION_DENIED")

        # Invalid argument on empty search query -> INVALID_ARGUMENT
        rc_inv, p_inv, _ = self.run_cli(
            ["token", "search", "--query", " ", "--workspace", str(self.project_dir)],
        )
        self.assertEqual(rc_inv, 1)
        self.assertFalse(p_inv["success"])
        self.assertEqual(p_inv["error"]["code"], "INVALID_ARGUMENT")

    def test_adapter_cli(self) -> None:
        rc1, p1, _ = self.run_cli(["adapter", "detect"])
        self.assertEqual(rc1, 0)
        self.assertTrue(p1["success"])
        self.assertEqual(
            [a["id"] for a in p1["data"]["agents"]],
            ["antigravity", "claude-code", "codex"],
        )

        gen_out = self.tmp_path / "gen-out"
        rc2, p2, _ = self.run_cli(["adapter", "generate", "--output", str(gen_out)])
        self.assertEqual(rc2, 0)
        self.assertTrue((gen_out / "antigravity.mcp_config.json").is_file())
        self.assertTrue((gen_out / "claude.project.mcp.json").is_file())
        self.assertTrue((gen_out / "codex.config.toml").is_file())

        rc3, p3, _ = self.run_cli(["adapter", "status"])
        self.assertEqual(rc3, 0)
        self.assertEqual(len(p3["data"]["agents"]), 3)

        # apply without --confirm must fail with INVALID_ARGUMENT
        rc_err, p_err, _ = self.run_cli(
            ["adapter", "apply", "--agent", "claude-code", "--workspace", str(self.project_dir)],
        )
        self.assertEqual(rc_err, 1)
        self.assertFalse(p_err["success"])
        self.assertEqual(p_err["error"]["code"], "INVALID_ARGUMENT")

        # apply with --dry-run must NOT create .mcp.json
        rc_dry, p_dry, _ = self.run_cli(
            [
                "adapter",
                "apply",
                "--agent",
                "claude-code",
                "--workspace",
                str(self.project_dir),
                "--dry-run",
            ],
        )
        self.assertEqual(rc_dry, 0)
        self.assertIn("dry-run project would-write:", p_dry["data"]["claude-code"])
        self.assertFalse((self.project_dir / ".mcp.json").exists())

        # apply with --confirm writes project .mcp.json cleanly
        rc4, p4, _ = self.run_cli(
            [
                "adapter",
                "apply",
                "--agent",
                "claude-code",
                "--workspace",
                str(self.project_dir),
                "--confirm",
            ],
        )
        self.assertEqual(rc4, 0)
        self.assertIn("project written:", p4["data"]["claude-code"])
        mcp_json = json.loads((self.project_dir / ".mcp.json").read_text(encoding="utf-8"))
        self.assertIn("uto", mcp_json["mcpServers"])

        # rollback without --confirm must fail with INVALID_ARGUMENT
        rc_rb_err, p_rb_err, _ = self.run_cli(
            ["adapter", "rollback", "--agent", "claude-code", "--workspace", str(self.project_dir)],
        )
        self.assertEqual(rc_rb_err, 1)
        self.assertFalse(p_rb_err["success"])
        self.assertEqual(p_rb_err["error"]["code"], "INVALID_ARGUMENT")

        # rollback --dry-run keeps .mcp.json intact
        rc_rb_dry, p_rb_dry, _ = self.run_cli(
            [
                "adapter",
                "rollback",
                "--agent",
                "claude-code",
                "--workspace",
                str(self.project_dir),
                "--dry-run",
            ],
        )
        self.assertEqual(rc_rb_dry, 0)
        self.assertIn("dry-run would-remove-created-file:", p_rb_dry["data"]["claude-code"])
        self.assertTrue((self.project_dir / ".mcp.json").is_file())

        # rollback --confirm removes the UTO-created .mcp.json cleanly
        rc_rb, p_rb, _ = self.run_cli(
            [
                "adapter",
                "rollback",
                "--agent",
                "claude-code",
                "--workspace",
                str(self.project_dir),
                "--confirm",
            ],
        )
        self.assertEqual(rc_rb, 0)
        self.assertIn("removed-created-file:", p_rb["data"]["claude-code"])
        self.assertFalse((self.project_dir / ".mcp.json").exists())

    def test_module_entrypoint_exit_codes(self) -> None:
        env = os.environ.copy()
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{SRC_DIR}{os.pathsep}{existing_pp}" if existing_pp else str(SRC_DIR)

        for module_name in ("requirement_router", "requirement_router.cli"):
            fail_proc = subprocess.run(
                [sys.executable, "-m", module_name, "unknown-cmd"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(fail_proc.returncode, 1)
            fail_payload = json.loads(fail_proc.stdout.strip())
            self.assertFalse(fail_payload["success"])
            self.assertEqual(fail_payload["error"]["code"], "INVALID_ARGUMENT")

            ok_proc = subprocess.run(
                [sys.executable, "-m", module_name, "--version"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(ok_proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
