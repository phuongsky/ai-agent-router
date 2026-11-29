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
        result = core.classify("demo-crm", "Danh sách học viên: thêm cột ngày sinh")
        self.assertEqual(result["status"], "classified")
        self.assertEqual(result["module"], "students")

    def test_semantic_module_is_validated(self) -> None:
        result = core.classify("demo-crm", "Bổ sung field phone", ai_module="teachers")
        self.assertEqual(result["status"], "classified")
        self.assertEqual(result["module"], "teachers")
        unknown = core.classify("demo-crm", "Bổ sung field phone", ai_module="billing")
        self.assertEqual(unknown["status"], "needs_clarification")

    def test_save_and_duplicate(self) -> None:
        kwargs = dict(
            project_id="demo-crm",
            request_text="Danh sách học viên: thêm cột ngày sinh",
            ai_module="students",
            title="Thêm cột ngày sinh",
            description="Hiển thị ngày sinh trong danh sách học viên.",
            ai_type="ui",
            acceptance_criteria=["Hiển thị ngày sinh", "Định dạng dd/MM/yyyy"],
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
        # Test creation of .gitignore
        self.assertTrue(core.ensure_gitignore_entry(test_dir))
        gi_content = (test_dir / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".requirement-router/", gi_content)

        # Test idempotency (no duplicate entries)
        self.assertFalse(core.ensure_gitignore_entry(test_dir))
        gi_content_2 = (test_dir / ".gitignore").read_text(encoding="utf-8")
        self.assertEqual(gi_content, gi_content_2)

        # Test appending to existing .gitignore
        test_dir_2 = self.tmp_path / "existing-git-project"
        test_dir_2.mkdir()
        (test_dir_2 / ".gitignore").write_text("node_modules/\n.env\n", encoding="utf-8")
        self.assertTrue(core.ensure_gitignore_entry(test_dir_2))
        gi_content_3 = (test_dir_2 / ".gitignore").read_text(encoding="utf-8")
        self.assertTrue(gi_content_3.startswith("node_modules/\n.env\n"))
        self.assertIn(".requirement-router/", gi_content_3)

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
            "Danh sách học viên: thêm cột ngày sinh",
            "students",
            title="Ngày sinh",
        )
        result = core.search_requirements("demo-crm", "ngày sinh")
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


if __name__ == "__main__":
    unittest.main()

