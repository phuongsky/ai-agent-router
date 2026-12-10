from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from requirement_router import core  # noqa: E402


class CoreTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.app_home = self.tmp_path / "home"
        self.registry_path = self.app_home / "projects.json"
        self._patches = [
            mock.patch.object(core, "APP_HOME", self.app_home),
            mock.patch.object(core, "REGISTRY_PATH", self.registry_path),
        ]
        for p in self._patches:
            p.start()

        self.project = self.tmp_path / "crm"
        self.project.mkdir()
        core.register_project("demo-crm", "Demo CRM", str(self.project))

    def tearDown(self) -> None:
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def test_register_and_classify_student(self) -> None:
        result = core.classify("demo-crm", "Student roster: add date of birth column")
        self.assertEqual(result["status"], "classified")
        self.assertEqual(result["module"], "students")

    def test_multilingual_classification(self) -> None:
        result = core.classify("demo-crm", "Danh sách học viên: thêm ngày sinh")
        self.assertEqual(result["status"], "classified")
        self.assertEqual(result["module"], "students")

    def test_semantic_module_is_validated(self) -> None:
        result = core.classify("demo-crm", "Add phone field", ai_module="teachers")
        self.assertEqual(result["status"], "classified")
        self.assertEqual(result["module"], "teachers")
        unknown = core.classify("demo-crm", "Add phone field", ai_module="billing")
        self.assertEqual(unknown["status"], "needs_clarification")

    def test_save_and_duplicate(self) -> None:
        kwargs = dict(
            project_id="demo-crm",
            request_text="Student roster: add date of birth column",
            ai_module="students",
            title="Add date of birth column",
            description="Display date of birth in student roster.",
            ai_type="ui",
            acceptance_criteria=["Display date of birth", "Format dd/MM/yyyy"],
        )
        first = core.save_requirement(**kwargs)
        second = core.save_requirement(**kwargs)
        self.assertEqual(first["status"], "saved")
        self.assertEqual(first["requirement_id"], "REQ-STU-0001")
        self.assertEqual(second["status"], "duplicate")
        target_path = Path(first["file"]).resolve()
        self.assertTrue(target_path.is_file())
        self.assertTrue(target_path.is_relative_to((self.project / ".requirement-router").resolve()))

    def test_default_modules_inside_config_dir(self) -> None:
        mods = core.default_modules()
        for m in mods["modules"]:
            self.assertTrue(m["file"].startswith(".requirement-router/"), f"{m['id']} file not in .requirement-router: {m['file']}")

    def test_ensure_gitignore_entry(self) -> None:
        test_dir = self.tmp_path / "git-project"
        test_dir.mkdir()
        # Test creation of .gitignore (Git-first: ignores transient/lock files only)
        self.assertTrue(core.ensure_gitignore_entry(test_dir))
        gi_content = (test_dir / ".gitignore").read_text(encoding="utf-8")
        self.assertNotIn(".requirement-router/\n", gi_content)
        self.assertIn("*.arr-tmp", gi_content)
        self.assertIn("*.lock", gi_content)

        # Test idempotency (no duplicate entries)
        self.assertFalse(core.ensure_gitignore_entry(test_dir))
        gi_content_2 = (test_dir / ".gitignore").read_text(encoding="utf-8")
        self.assertEqual(gi_content, gi_content_2)

        # Test appending to existing .gitignore while keeping shareable dirs tracked
        test_dir_2 = self.tmp_path / "existing-git-project"
        test_dir_2.mkdir()
        (test_dir_2 / ".gitignore").write_text("node_modules/\n.env\n", encoding="utf-8")
        self.assertTrue(core.ensure_gitignore_entry(test_dir_2))
        gi_content_3 = (test_dir_2 / ".gitignore").read_text(encoding="utf-8")
        self.assertTrue(gi_content_3.startswith("node_modules/\n.env\n"))
        self.assertIn("*.arr-tmp", gi_content_3)

        # Existing whole-directory ignore is respected as explicit private-mode choice
        test_dir_3 = self.tmp_path / "private-git-project"
        test_dir_3.mkdir()
        (test_dir_3 / ".gitignore").write_text(".requirement-router/\n", encoding="utf-8")
        self.assertFalse(core.ensure_gitignore_entry(test_dir_3))

    def test_reject_path_traversal(self) -> None:
        config = self.project / ".requirement-router" / "modules.json"
        data = json.loads(config.read_text(encoding="utf-8"))
        data["modules"][0]["file"] = "../../outside.md"
        config.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(core.UnsafePath):
            core.get_modules(core.get_project("demo-crm"))

    def test_search(self) -> None:
        core.save_requirement(
            "demo-crm",
            "Student roster: add date of birth column",
            "students",
            title="Date of birth",
        )
        result = core.search_requirements("demo-crm", "date of birth")
        self.assertTrue(result["results"])

    def test_slugify(self) -> None:
        self.assertEqual(core.slugify("My CRM App"), "my-crm-app")
        self.assertEqual(core.slugify("Học Viện 123"), "hoc-vien-123")
        self.assertEqual(core.slugify("---special@#name---"), "special-name")
        self.assertEqual(core.slugify(""), "project")
        self.assertEqual(core.slugify("@#$%---!"), "project")

    def test_auto_register_and_find(self) -> None:
        new_proj = self.tmp_path / "custom-service"
        new_proj.mkdir()
        res = core.auto_register_project(path=new_proj)
        self.assertEqual(res["project_id"], "custom-service")
        self.assertIs(res["created_config"], True)

        # Finding by path inside project
        sub_dir = new_proj / "src" / "deep"
        sub_dir.mkdir(parents=True)
        found = core.find_project_by_path(sub_dir)
        self.assertIsNotNone(found)
        self.assertEqual(found["id"], "custom-service")

        # Re-register preserves existing modules.json
        res2 = core.auto_register_project(path=new_proj)
        self.assertIs(res2["created_config"], False)

    def test_auto_register_missing_directory_raises(self) -> None:
        missing_dir = self.tmp_path / "does-not-exist"
        with self.assertRaises(core.RouterError):
            core.auto_register_project(path=missing_dir)

    def test_scan_project(self) -> None:
        # Set up a sample project structure
        proj_dir = self.tmp_path / "sample-app"
        proj_dir.mkdir()
        (proj_dir / "package.json").write_text('{"name": "sample"}', encoding="utf-8")
        (proj_dir / "README.md").write_text("# Sample App", encoding="utf-8")
        (proj_dir / ".env").write_text("SECRET=123", encoding="utf-8")
        (proj_dir / "server.key").write_text("PRIVATE KEY", encoding="utf-8")

        features_dir = proj_dir / "src" / "features" / "orders"
        features_dir.mkdir(parents=True)
        (features_dir / "order.service.ts").write_text("// service", encoding="utf-8")

        models_dir = proj_dir / "app" / "Models"
        models_dir.mkdir(parents=True)
        (models_dir / "Order.php").write_text("<?php class Order {}", encoding="utf-8")

        routes_dir = proj_dir / "routes"
        routes_dir.mkdir()
        (routes_dir / "web.php").write_text("<?php Route::get('/orders');", encoding="utf-8")

        node_modules = proj_dir / "node_modules" / "express"
        node_modules.mkdir(parents=True)
        (node_modules / "index.js").write_text("// express", encoding="utf-8")

        core.register_project("sample-app", "Sample App", str(proj_dir))

        scan_result = core.scan_project("sample-app")
        self.assertEqual(scan_result["project_id"], "sample-app")
        manifest_paths = [m["path"] for m in scan_result["manifests"]]
        self.assertIn("package.json", manifest_paths)
        self.assertIn("app/Models/Order.php", scan_result["model_files"])
        self.assertIn("routes/web.php", scan_result["route_files"])
        self.assertIn("README.md", scan_result["docs"])

        # Check candidate_dirs
        candidate_paths = [c["path"] for c in scan_result["candidate_dirs"]]
        self.assertIn("src/features/orders", candidate_paths)
        self.assertIn("app/Models", candidate_paths)

        # Ensure secrets and node_modules are ignored
        all_reported = (
            scan_result["model_files"]
            + scan_result["route_files"]
            + scan_result["docs"]
            + [m["path"] for m in scan_result["manifests"]]
            + [c["path"] for c in scan_result["candidate_dirs"]]
        )
        for item in all_reported:
            self.assertFalse(item.startswith("node_modules"))
            self.assertNotIn(".env", item)
            self.assertNotIn("server.key", item)

        # Verify new_modules.json was generated inside .requirement-router
        new_modules_path = proj_dir / ".requirement-router" / "new_modules.json"
        self.assertTrue(new_modules_path.is_file())
        self.assertEqual(scan_result["new_modules_file"], ".requirement-router/new_modules.json")
        new_mods_data = json.loads(new_modules_path.read_text(encoding="utf-8"))
        inferred_ids = [m["id"] for m in new_mods_data.get("modules", [])]
        self.assertIn("orders", inferred_ids)

    def test_add_modules(self) -> None:
        proj_dir = self.tmp_path / "mod-app"
        proj_dir.mkdir()
        core.register_project("mod-app", "Mod App", str(proj_dir))

        # Add valid new modules
        batch = [
            {
                "id": "orders",
                "name": "Orders",
                "file": ".requirement-router/requirements/orders/orders-requirement.md",
                "aliases": ["orders", "order", "đơn hàng", "don hang"],
            },
            {
                "id": "calendar",
                "name": "Calendar",
                "file": ".requirement-router/requirements/calendar/calendar-requirement.md",
                "aliases": ["calendar", "lịch", "lich"],
            },
        ]
        res = core.add_modules("mod-app", batch)
        self.assertIn("orders", res["added"])
        self.assertIn("calendar", res["added"])
        self.assertEqual(res["skipped"], [])
        self.assertEqual(res["rejected"], [])

        # Test duplicate ID skip and alias conflict rejection
        batch2 = [
            {
                "id": "orders",  # duplicate ID -> skipped_existing
                "name": "Orders Duplicate",
                "file": ".requirement-router/requirements/orders/orders.md",
                "aliases": ["orders-new"],
            },
            {
                "id": "sales-conflict",  # alias conflict with existing 'orders' alias 'don hang'
                "name": "Sales Conflict",
                "file": ".requirement-router/requirements/sales/sales.md",
                "aliases": ["don hang", "sales"],
            },
            {
                "id": "invoices",  # valid new module
                "name": "Invoices",
                "file": ".requirement-router/requirements/invoices/invoices.md",
                "aliases": ["invoices", "invoice", "hóa đơn", "hoa don"],
            },
        ]
        res2 = core.add_modules("mod-app", batch2)
        self.assertIn("invoices", res2["added"])
        self.assertEqual(res2["skipped"], [{"id": "orders", "reason": "skipped_existing"}])
        self.assertEqual(len(res2["rejected"]), 1)
        self.assertEqual(res2["rejected"][0]["id"], "sales-conflict")
        self.assertEqual(res2["rejected"][0]["code"], "ALIAS_CONFLICT")

        # Test dry-run: leaves modules.json unchanged
        before_count = len(core.get_modules(core.get_project("mod-app")))
        dry_batch = [
            {
                "id": "dry-module",
                "name": "Dry Module",
                "file": ".requirement-router/requirements/dry/dry.md",
                "aliases": ["dry"],
            }
        ]
        dry_res = core.add_modules("mod-app", dry_batch, dry_run=True)
        self.assertIn("dry-module", dry_res["added"])
        after_count = len(core.get_modules(core.get_project("mod-app")))
        self.assertEqual(before_count, after_count)

    def test_add_modules_validation_errors(self) -> None:
        proj_dir = self.tmp_path / "val-app"
        proj_dir.mkdir()
        core.register_project("val-app", "Val App", str(proj_dir))

        # Invalid ID (capital letters, symbols)
        bad_id = [{"id": "Bad_ID", "name": "Bad", "file": ".requirement-router/r.md", "aliases": ["bad"]}]
        with self.assertRaises(core.RouterError):
            core.add_modules("val-app", bad_id)

        # Unsafe path
        bad_path = [{"id": "unsafe", "name": "Unsafe", "file": "../../outside.md", "aliases": ["unsafe"]}]
        with self.assertRaises(core.RouterError):
            core.add_modules("val-app", bad_path)

        # Unknown keys
        extra_keys = [{"id": "extra", "name": "Extra", "file": ".requirement-router/r.md", "aliases": ["extra"], "unknown": True}]
        with self.assertRaises(core.RouterError):
            core.add_modules("val-app", extra_keys)

    def test_sync_status(self) -> None:
        proj_dir = self.tmp_path / "sync-app"
        proj_dir.mkdir()
        core.register_project("sync-app", "Sync App", str(proj_dir))

        # Add duplicate requirement IDs
        req_file = proj_dir / ".requirement-router" / "requirements" / "students" / "student-requirement.md"
        req_file.parent.mkdir(parents=True, exist_ok=True)
        req_file.write_text(
            "## REQ-STU-0001: Student One\n\nContent\n\n## REQ-STU-0001: Student Duplicate\n\nContent 2",
            encoding="utf-8",
        )

        status = core.get_sync_status("sync-app")
        self.assertEqual(status["project_id"], "sync-app")
        self.assertEqual(len(status["duplicate_ids"]), 1)
        self.assertEqual(status["duplicate_ids"][0]["id"], "REQ-STU-0001")
        self.assertEqual(len(status["duplicate_ids"][0]["locations"]), 2)
        self.assertFalse(status["context_block"]["exists"])
        self.assertTrue(status["context_block"]["stale"])

    def test_sync_context(self) -> None:
        proj_dir = self.tmp_path / "ctx-app"
        proj_dir.mkdir()
        core.register_project("ctx-app", "Ctx App", str(proj_dir))

        # 1. Missing targets default into hidden tool folders (.agent, .claude, .gemini, .codex)
        res = core.sync_context("ctx-app", targets=["AGENTS.md", "CLAUDE.md", "GEMINI.md", "CODEX.md"])
        self.assertEqual(res["project_id"], "ctx-app")
        for expected in (".agent/AGENTS.md", ".claude/CLAUDE.md", ".gemini/GEMINI.md", ".codex/CODEX.md"):
            self.assertIn(expected, res["targets_created"])
            self.assertTrue((proj_dir / expected).is_file())

        agents_content = (proj_dir / ".agent" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("<!-- arr:begin v1 -->", agents_content)
        self.assertIn("<!-- arr:end -->", agents_content)
        self.assertIn("Requirements Index", agents_content)

        claude_content = (proj_dir / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        gemini_content = (proj_dir / ".gemini" / "GEMINI.md").read_text(encoding="utf-8")
        self.assertIn("@../.agent/AGENTS.md", claude_content)
        self.assertIn("@../.agent/AGENTS.md", gemini_content)

        # Requirements _index.md links dynamically to .agent/AGENTS.md
        core.ensure_requirements_meta_files("ctx-app", create_if_missing=True)
        idx_text = (proj_dir / ".requirement-router" / "requirements" / "_index.md").read_text(encoding="utf-8")
        self.assertIn("(../../.agent/AGENTS.md)", idx_text)

        # Sync status points at the resolved .agent/AGENTS.md target
        status_res = core.get_sync_status("ctx-app")
        self.assertEqual(status_res["context_block"]["target"], ".agent/AGENTS.md")
        self.assertTrue(status_res["context_block"]["exists"])

        # 2. Update existing .agent/AGENTS.md preserves surrounding content
        outdated_block = agents_content.replace("Requirements Index", "Old Index")
        (proj_dir / ".agent" / "AGENTS.md").write_text(
            "# Top Header\n\n" + outdated_block + "\n# Bottom Notes", encoding="utf-8"
        )
        res_update = core.sync_context("ctx-app", targets=["AGENTS.md"])
        self.assertIn(".agent/AGENTS.md", res_update["targets_updated"])
        updated_content = (proj_dir / ".agent" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(updated_content.startswith("# Top Header"))
        self.assertTrue(updated_content.endswith("# Bottom Notes"))
        self.assertIn("Requirements Index", updated_content)

        # 3. Corrupted marker raises
        (proj_dir / ".agent" / "AGENTS.md").write_text("<!-- arr:begin v1 --> missing end", encoding="utf-8")
        with self.assertRaises(core.RouterError):
            core.sync_context("ctx-app", targets=["AGENTS.md"])

    def test_sync_context_discovers_existing_files_across_codebase(self) -> None:
        proj_dir = self.tmp_path / "discover-app"
        proj_dir.mkdir()
        (proj_dir / "node_modules" / "pkg").mkdir(parents=True)
        (proj_dir / "node_modules" / "pkg" / "AGENTS.md").write_text("# Ignore me\n", encoding="utf-8")
        (proj_dir / "AGENTS.md").write_text("# Root Agents\n", encoding="utf-8")
        (proj_dir / "docs").mkdir()
        (proj_dir / "docs" / "claude.md").write_text("# Docs Claude\n", encoding="utf-8")
        core.register_project("discover-app", "Discover App", str(proj_dir))

        res = core.sync_context("discover-app", targets=["AGENTS.md", "CLAUDE.md", "GEMINI.md"])
        self.assertIn("AGENTS.md", res["targets_updated"])
        self.assertIn("docs/claude.md", res["targets_updated"])
        self.assertIn(".gemini/GEMINI.md", res["targets_created"])
        self.assertNotIn("node_modules/pkg/AGENTS.md", res["targets_updated"])
        self.assertEqual((proj_dir / "node_modules" / "pkg" / "AGENTS.md").read_text(encoding="utf-8"), "# Ignore me\n")

        self.assertIn("@../AGENTS.md", (proj_dir / "docs" / "claude.md").read_text(encoding="utf-8"))
        self.assertIn("@../AGENTS.md", (proj_dir / ".gemini" / "GEMINI.md").read_text(encoding="utf-8"))
        core.ensure_requirements_meta_files("discover-app", create_if_missing=True)
        idx_text = (proj_dir / ".requirement-router" / "requirements" / "_index.md").read_text(encoding="utf-8")
        self.assertIn("(../../AGENTS.md)", idx_text)

    def test_export_requirements(self) -> None:
        proj_dir = self.tmp_path / "export-app"
        proj_dir.mkdir()
        core.register_project("export-app", "Export App", str(proj_dir))

        req_file = proj_dir / ".requirement-router" / "requirements" / "students" / "student-requirement.md"
        req_file.parent.mkdir(parents=True, exist_ok=True)
        req_file.write_text("## REQ-STU-0001: First Requirement\n\nAcceptance criteria.", encoding="utf-8")

        # Dry run
        dry_res = core.export_requirements("export-app", dry_run=True)
        self.assertTrue(dry_res["dry_run"])
        self.assertEqual(dry_res["requirements_count"], 1)
        self.assertFalse((proj_dir / ".requirement-router" / "export" / "requirements-bundle.md").exists())

        # Real export
        res = core.export_requirements("export-app", dry_run=False)
        self.assertFalse(res["dry_run"])
        bundle_path = proj_dir / ".requirement-router" / "export" / "requirements-bundle.md"
        self.assertTrue(bundle_path.is_file())
        bundle_text = bundle_path.read_text(encoding="utf-8")
        self.assertIn("# Requirements Bundle — Export App", bundle_text)
        self.assertIn("Table of Contents", bundle_text)
        self.assertIn("REQ-STU-0001: First Requirement", bundle_text)

    def test_analysis_plan_generation_and_sync(self) -> None:
        save_res = core.save_requirement(
            project_id="demo-crm",
            request_text="Student roster: add date of birth column",
            ai_module="students",
            title="Add date of birth column",
            description="Display date of birth in student table.",
            ai_type="ui",
            acceptance_criteria=["Display date of birth", "Format dd/MM/yyyy"],
        )
        self.assertEqual(save_res["status"], "saved")
        self.assertIn("analysis_plan_file", save_res)
        plan_path = Path(save_res["analysis_plan_file"])
        self.assertTrue(plan_path.is_file())
        self.assertTrue(plan_path.name.endswith("-analysis-plan.md"))

        content = plan_path.read_text(encoding="utf-8")
        self.assertIn("# Students — Requirement Analysis & Implementation Plan", content)
        self.assertIn("REQ-STU-0001", content)
        self.assertIn("Add date of birth column", content)
        self.assertIn("- [ ] [REQ-STU-0001] Display date of birth", content)

        # Mark an item as checked and add custom user notes
        modified = content.replace("- [ ] [REQ-STU-0001] Display date of birth", "- [x] [REQ-STU-0001] Display date of birth")
        modified += "\n\n### Custom Notes\n- Keep existing pagination untouched.\n"
        plan_path.write_text(modified, encoding="utf-8")

        # Save a second requirement
        save_res_2 = core.save_requirement(
            project_id="demo-crm",
            request_text="Student roster: filter by birth year",
            ai_module="students",
            title="Filter by birth year",
            description="Allow filtering students by birth year dropdown.",
            ai_type="feature",
            acceptance_criteria=["Filter dropdown on top bar"],
        )
        self.assertEqual(save_res_2["status"], "saved")

        updated_content = plan_path.read_text(encoding="utf-8")
        # Check both requirements are present
        self.assertIn("REQ-STU-0001", updated_content)
        self.assertIn("REQ-STU-0002", updated_content)
        self.assertIn("- [ ] [REQ-STU-0002] Filter dropdown on top bar", updated_content)
        # Check user modifications were preserved
        self.assertIn("- [x] [REQ-STU-0001] Display date of birth", updated_content)
        self.assertIn("Keep existing pagination untouched.", updated_content)

        # Verify requirement file is returned and exists
        req_file_path = Path(save_res_2["analysis_plan_file"])
        req_md = req_file_path.with_name(req_file_path.name.replace("-analysis-plan.md", ".md"))
        self.assertTrue(req_md.is_file(), "Requirement listing file must exist alongside the analysis plan")

        # Test plan generator function directly for all modules
        all_res = core.generate_all_analysis_plans("demo-crm")
        self.assertEqual(all_res["project_id"], "demo-crm")
        self.assertGreaterEqual(len(all_res["plans"]), 1)
        for plan_entry in all_res["plans"]:
            self.assertIn("requirement_file", plan_entry)
            self.assertTrue(Path(plan_entry["requirement_file"]).is_file())

    def test_analysis_plan_creates_requirement_file_when_missing(self) -> None:
        """arr plan on a fresh module with no saved requirements must still create both files."""
        fresh_dir = self.tmp_path / "fresh-plan"
        fresh_dir.mkdir()
        core.auto_register_project(path=fresh_dir, project_id="fresh-plan", name="Fresh Plan")

        # Confirm requirement file does NOT exist yet
        rr_dir = fresh_dir / ".requirement-router"
        req_file = rr_dir / "requirements" / "students" / "student-requirement.md"
        plan_file = rr_dir / "requirements" / "students" / "student-requirement-analysis-plan.md"
        self.assertFalse(req_file.is_file(), "Requirement file should not exist before first plan call")

        # Call plan — both files must now be created
        res = core.generate_or_update_analysis_plan("fresh-plan", "students")
        self.assertEqual(res["status"], "created")
        self.assertTrue(res["requirement_file_created"], "requirement_file_created must be True when file was absent")
        self.assertIn("requirement_file", res)
        self.assertTrue(req_file.is_file(), "Requirement listing file must be created by plan")
        self.assertTrue(plan_file.is_file(), "Analysis plan file must be created by plan")

        # Calling plan again must be idempotent — requirement_file_created is now False
        res2 = core.generate_or_update_analysis_plan("fresh-plan", "students")
        self.assertFalse(res2["requirement_file_created"], "requirement_file_created must be False when file already exists")

    def test_init_governance_structure(self) -> None:
        proj_dir = self.tmp_path / "gov-crm"
        proj_dir.mkdir()
        core.auto_register_project(path=proj_dir, project_id="gov-crm", name="Gov CRM")

        # 1. Initialize governance
        gov_res = core.init_governance("gov-crm")
        self.assertEqual(gov_res["status"], "initialized")
        gov_path = proj_dir / ".requirement-router" / "governance"
        self.assertTrue(gov_path.is_dir())
        self.assertTrue((gov_path / ".sleuth").is_dir())
        self.assertTrue((gov_path / ".sleuth" / "README.md").is_file())
        self.assertTrue((gov_path / ".doc").is_dir())
        self.assertTrue((gov_path / ".doc" / "README.md").is_file())
        self.assertTrue((gov_path / ".dbs").is_dir())
        self.assertTrue((gov_path / ".dbs" / "README.md").is_file())
        br_path = gov_path / "business-rules"
        self.assertTrue(br_path.is_dir())

        # Core docs under business-rules/
        self.assertTrue((br_path / "README.md").is_file())
        self.assertTrue((br_path / "GOVERNANCE.md").is_file())
        self.assertTrue((br_path / "RULE-INDEX.md").is_file())
        self.assertTrue((br_path / "RULE-CHANGE-POLICY.md").is_file())
        self.assertTrue((br_path / "RULE-PRIORITY.md").is_file())

        # Schemas under business-rules/schemas/
        self.assertTrue((br_path / "schemas" / "business-rule.schema.json").is_file())
        self.assertTrue((br_path / "schemas" / "change-request.schema.json").is_file())
        self.assertTrue((br_path / "schemas" / "impact-report.schema.json").is_file())

        # Templates under business-rules/templates/
        self.assertTrue((br_path / "templates" / "rule.template.yaml").is_file())
        self.assertTrue((br_path / "templates" / "rule.template.md").is_file())
        self.assertTrue((br_path / "templates" / "change.template.yaml").is_file())
        self.assertTrue((br_path / "templates" / "impact.template.yaml").is_file())

        # Changes & changelog under business-rules/
        self.assertTrue((br_path / "changes" / "proposals").is_dir())
        self.assertTrue((br_path / "changes" / "approved").is_dir())
        self.assertTrue((br_path / "changes" / "rejected").is_dir())
        self.assertTrue((br_path / "changelog" / "CHANGELOG.md").is_file())

        # Rules under business-rules/rules/: core + module subfolders from modules.json
        self.assertTrue((br_path / "rules" / "core" / "BR-CORE-001" / "rule.yaml").is_file())
        self.assertTrue((br_path / "rules" / "students").is_dir())
        self.assertTrue((br_path / "rules" / "teachers").is_dir())

        # Scripts & AI guides per Idea.md lines 150-164
        self.assertTrue((gov_path / "scripts" / "brg" / "validate-rules.ps1").is_file())
        self.assertTrue((gov_path / ".ai" / "brg" / "BRG-MASTER.md").is_file())
        self.assertTrue((gov_path / ".ai" / "brg" / "AI-WORKFLOW.md").is_file())
        self.assertTrue((gov_path / ".ai" / "brg" / "IMPACT-ANALYSIS.md").is_file())
        self.assertTrue((gov_path / ".ai" / "brg" / "DEVELOPMENT-CHECKLIST.md").is_file())

        # 2. Status inspection
        status_res = core.get_governance_status("gov-crm")
        self.assertTrue(status_res["initialized"])
        self.assertIn("students", status_res["modules"])
        self.assertGreaterEqual(status_res["rules_count"], 1)

        # 3. Idempotency test (no overwrite unless force)
        custom_rule_file = br_path / "rules" / "students" / "BR-STU-001" / "rule.yaml"
        custom_rule_file.parent.mkdir(parents=True, exist_ok=True)
        custom_rule_file.write_text("id: BR-STU-001\ntitle: Custom Rule", encoding="utf-8")

        second_init = core.init_governance("gov-crm", force=False)
        self.assertEqual(second_init["status"], "already_initialized")
        self.assertIn("Custom Rule", custom_rule_file.read_text(encoding="utf-8"))

    def test_requirements_meta_files_lifecycle(self) -> None:
        """Verify _index.md and _routing-rules.md are ONLY generated after requirements/ directory exists."""
        proj_dir = self.tmp_path / "meta-crm"
        proj_dir.mkdir()
        core.auto_register_project(path=proj_dir, project_id="meta-crm", name="Meta CRM")

        rr_dir = proj_dir / ".requirement-router"
        req_dir = rr_dir / "requirements"
        index_file = req_dir / "_index.md"
        routing_file = req_dir / "_routing-rules.md"

        # 1. Before requirements/ exists: ensure_requirements_meta_files skips without creating files
        self.assertFalse(req_dir.exists())
        skip_res = core.ensure_requirements_meta_files("meta-crm", create_if_missing=False)
        self.assertEqual(skip_res["status"], "skipped")
        self.assertFalse(index_file.exists())
        self.assertFalse(routing_file.exists())

        # 2. Saving first requirement creates requirements/ and generates both meta files
        save_res = core.save_requirement(
            project_id="meta-crm",
            request_text="Student roster: add date of birth column",
            ai_module="students",
            title="Add date of birth column",
            description="Display date of birth in student roster.",
            ai_type="ui",
            acceptance_criteria=["Display date of birth"],
        )
        self.assertEqual(save_res["status"], "saved")
        self.assertTrue(req_dir.is_dir())
        self.assertTrue(index_file.is_file(), "_index.md must be generated after requirements folder is created")
        self.assertTrue(routing_file.is_file(), "_routing-rules.md must be generated after requirements folder is created")
        self.assertIn("index_file", save_res)
        self.assertIn("routing_rules_file", save_res)

        # 3. Inspect _routing-rules.md content: autonomous capture directive & routing dictionary
        routing_content = routing_file.read_text(encoding="utf-8")
        self.assertIn("CHỈ THỊ QUAN TRỌNG DÀNH CHO AI AGENT", routing_content)
        self.assertIn("ZERO-PROMPT AUTONOMOUS CAPTURE", routing_content)
        self.assertIn("students", routing_content)
        self.assertIn("STU", routing_content)

        # 4. Inspect _index.md content: statistics & recent requirements table
        index_content = index_file.read_text(encoding="utf-8")
        self.assertIn("# AI Requirement Router — Bảng Chỉ Mục Tổng Hợp (Master Index)", index_content)
        self.assertIn("REQ-STU-0001", index_content)
        self.assertIn("Add date of birth column", index_content)
        self.assertIn("students", index_content)


if __name__ == "__main__":
    unittest.main()

