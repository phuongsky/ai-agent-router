from __future__ import annotations

import json
import multiprocessing as mp
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from requirement_router import _fsutil, core, secret_filter, token_optimizer  # noqa: E402


def _save_worker(app_home: str, project: str, i: int, gate: object) -> None:
    home = Path(app_home)
    core.APP_HOME = home
    core.REGISTRY_PATH = home / "projects.json"
    gate.wait()  # type: ignore[attr-defined]
    core.save_requirement(project, f"Unique request number {i} about students", "students",
                          title=f"Req {i}")


class ConcurrencyTest(unittest.TestCase):
    def test_parallel_saves_lose_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            home = tmp_path / "home"
            proj = tmp_path / "crm"
            proj.mkdir()
            with mock.patch.object(core, "APP_HOME", home), \
                    mock.patch.object(core, "REGISTRY_PATH", home / "projects.json"):
                core.register_project("crm", "crm", str(proj))
            n = 8
            ctx = mp.get_context("spawn" if sys.platform == "win32" else "fork")
            gate = ctx.Barrier(n)
            procs = [ctx.Process(target=_save_worker, args=(str(home), "crm", i, gate))
                     for i in range(n)]
            for proc in procs:
                proc.start()
            for proc in procs:
                proc.join(60)
                self.assertEqual(proc.exitcode, 0)
            text = (proj / ".requirement-router/requirements/students/student-requirement.md"
                    ).read_text(encoding="utf-8")
            self.assertEqual(text.count("## REQ-STU-"), n)
            ids = [ln for ln in text.splitlines() if ln.startswith("## REQ-")]
            self.assertEqual(len({ln.split(":")[0] for ln in ids}), n)

    def test_atomic_write_unique_temp_and_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "a" / "f.txt"
            _fsutil.atomic_write_text(target, "x\n")
            self.assertEqual(target.read_text(), "x\n")
            self.assertEqual([p.name for p in target.parent.iterdir()], ["f.txt"])

    def test_file_lock_times_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "t"
            with _fsutil.file_lock(target), \
                    self.assertRaises(TimeoutError), \
                    _fsutil.file_lock(target, timeout=0.2):
                pass


class SecretTest(unittest.TestCase):
    def test_names(self) -> None:
        for name in (".npmrc", "credentials.json", "my-secret.yaml", "prod.tfvars", "id_rsa.pub"):
            self.assertTrue(secret_filter.is_secret_name(name), name)
        for name in (".env.example", "secret_filter.py", "README.md"):
            self.assertFalse(secret_filter.is_secret_name(name), name)

    def test_redaction(self) -> None:
        text = ('password = "hunter2hunter2"\nkey AKIAABCDEFGHIJKLMNOP\n'
                'url=postgres://admin:s3cr3tpw@db/x\ntokens = []\n')
        out, n = secret_filter.redact_text(text)
        self.assertGreaterEqual(n, 3)
        for leaked in ("hunter2hunter2", "AKIAABCDEFGHIJKLMNOP", "s3cr3tpw"):
            self.assertNotIn(leaked, out)
        self.assertIn("tokens = []", out)

    def test_search_redacts_and_default_workspace_is_restricted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            (ws / "cfg.py").write_text('API_KEY = "abcd1234efgh5678"\n', encoding="utf-8")
            with mock.patch.dict(os.environ, {"UTO_WORKSPACES": "", "UTO_DATA_DIR": tmp}), \
                    mock.patch.object(core, "REGISTRY_PATH", Path(tmp) / "none.json"), \
                    mock.patch.object(core, "APP_HOME", Path(tmp)):
                with self.assertRaises(PermissionError):
                    token_optimizer.safe_workspace(str(ws))
                cwd = os.getcwd()
                os.chdir(ws)
                try:
                    res = token_optimizer.search_context(str(ws), "API_KEY")
                finally:
                    os.chdir(cwd)
            self.assertNotIn("abcd1234efgh5678", json.dumps(res))
            self.assertTrue(res["results"][0].get("redacted"))


class IdAndDuplicateTest(unittest.TestCase):
    def test_prefix_only_lengthens_on_collision(self) -> None:
        self.assertEqual(core._id_prefix("students", ["students", "teachers"]), "STU")
        a = core._id_prefix("student-attendance", ["student-attendance", "student-grade"])
        b = core._id_prefix("student-grade", ["student-attendance", "student-grade"])
        self.assertNotEqual(a, b)

    def test_next_id_continues_from_legacy_prefix(self) -> None:
        text = "## REQ-STU-0007: x\n"
        self.assertEqual(core._next_id(text, "STUATT", "STU"), "REQ-STUATT-0008")

    def test_short_request_not_flagged_as_duplicate(self) -> None:
        current = "Original Request\n> Please add a class column to the student roster table\n"
        self.assertFalse(core._is_contained_duplicate("add class column", current))
        long_req = "Please add a class column to the student roster table"
        self.assertTrue(core._is_contained_duplicate(long_req, current))


class GitignoreTest(unittest.TestCase):
    def test_does_not_ignore_shareable_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertTrue(core.ensure_gitignore_entry(root))
            content = (root / ".gitignore").read_text()
            self.assertNotIn(".requirement-router/\n", content)
            self.assertIn("*.arr-tmp", content)
            self.assertFalse(core.ensure_gitignore_entry(root))

    def test_respects_existing_private_choice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".gitignore").write_text(".requirement-router/\n")
            self.assertFalse(core.ensure_gitignore_entry(root))


if __name__ == "__main__":
    unittest.main()
