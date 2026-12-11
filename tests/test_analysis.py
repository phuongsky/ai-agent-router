from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from requirement_router import analysis, cli, core, token_optimizer  # noqa: E402

HAS_GIT = shutil.which("git") is not None
BODY = "## TL;DR\nMenu X: XController.Show() loads items; XView renders them.\n\n## Details\nflow\n"
SUBJECT = "menu-x-display-flow"
MODULE = "general"


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class AnalysisTestCase(unittest.TestCase):
    use_git = True

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.project = tmp / "demo"
        (self.project / "src").mkdir(parents=True)
        (self.project / "docs").mkdir()
        (self.project / "src" / "XController.cs").write_text("class X { Show() {} }\n")
        (self.project / "src" / "XView.cshtml").write_text("<div>@Model</div>\n")
        (self.project / "docs" / "spec.pdf").write_bytes(b"%PDF-1.4 v1")
        if self.use_git:
            _git(self.project, "init", "-q")
            _git(self.project, "config", "user.email", "t@example.com")
            _git(self.project, "config", "user.name", "t")
            _git(self.project, "add", "-A")
            _git(self.project, "commit", "-qm", "init")
        self._orig_cwd = Path.cwd()
        self._patches = [
            mock.patch.object(core, "APP_HOME", tmp / "home"),
            mock.patch.object(core, "REGISTRY_PATH", tmp / "home" / "projects.json"),
            mock.patch.dict(os.environ, {"UTO_DATA_DIR": str(tmp / "uto"), "UTO_WORKSPACES": ""}),
        ]
        for p in self._patches:
            p.start()
        rc, payload = self.run_cli(["register", str(self.project), "--id", "demo", "--no-scan"])
        self.assertEqual(rc, 0, payload)

    def tearDown(self) -> None:
        os.chdir(self._orig_cwd)
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def run_cli(self, argv: list[str]) -> tuple[int, dict]:
        os.chdir(self.project)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = cli.main(argv)
        return rc, json.loads(out.getvalue().strip())

    def ok(self, argv: list[str]) -> dict:
        rc, payload = self.run_cli(argv)
        self.assertEqual(rc, 0, payload)
        self.assertTrue(payload["success"], payload)
        return payload["data"]

    def err(self, argv: list[str]) -> str:
        rc, payload = self.run_cli(argv)
        self.assertEqual(rc, 1, payload)
        self.assertFalse(payload["success"])
        return payload["error"]["code"]

    def save(self, *extra: str, body: str | None = BODY, sources: tuple[str, ...] = (
            "src/XController.cs", "src/XView.cshtml", "docs/spec.pdf")) -> dict:
        argv = ["analysis", "save", "--subject", SUBJECT, "--module", MODULE,
                "--title", "Menu X display flow", "--alias", "menu X", "--agent", "tester"]
        for s in sources:
            argv += ["--source", s]
        if body is not None:
            argv += ["--body", body]
        return self.ok([*argv, *extra])

    def check(self, *extra: str) -> dict:
        return self.ok(["analysis", "check", "--subject", SUBJECT, *extra])

    def sidecar(self) -> Path:
        return (self.project / analysis.ANALYSIS_REL / MODULE / f"{SUBJECT}.sources.json")


@unittest.skipUnless(HAS_GIT, "git is required")
class AnalysisGitTests(AnalysisTestCase):
    def test_save_find_reuse(self) -> None:
        self.assertEqual(self.ok(["analysis", "find", "--query", "menu X"])["decision"], "analyze_new")
        saved = self.save()
        self.assertEqual(saved["status"], "saved")
        self.assertEqual(saved["version"], 1)
        self.assertEqual(saved["sources"], {"code": 2, "doc": 1})
        self.assertTrue((self.project / saved["file"]).is_file())
        self.assertTrue(
            (self.project / saved["index"]).read_text(encoding="utf-8").count(SUBJECT) >= 1)

        found = self.ok(["analysis", "find", "--query", "Phân tích luồng code và logic hiển thị dữ liệu của menu X"])
        self.assertEqual(found["decision"], "use_cached")
        hit = found["hits"][0]
        self.assertEqual(hit["status"], "fresh")
        self.assertIn("XController", hit["tldr"])

        # diacritic-free paraphrase still hits through the alias
        again = self.ok(["analysis", "find", "--query", "phan tich luong hien thi menu x"])
        self.assertEqual(again["decision"], "use_cached")

        unrelated = self.ok(["analysis", "find", "--query", "invoice payment gateway retry"])
        self.assertEqual(unrelated["decision"], "analyze_new")

    def test_cache_hit_records_token_stats(self) -> None:
        self.save()
        self.ok(["analysis", "find", "--query", "menu X"])
        conn = sqlite3.connect(token_optimizer.stats_db())
        try:
            n = conn.execute(
                "SELECT COUNT(*) FROM events WHERE tool='analysis_cache_hit'").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(n, 1)

    def test_code_change_makes_stale_with_git_delta_then_rebaseline(self) -> None:
        self.save()
        (self.project / "src" / "XController.cs").write_text("class X { Show() { Load(); } }\n")
        res = self.check()
        self.assertEqual(res["status"], "stale")
        self.assertEqual([s["path"] for s in res["stale_sources"]], ["src/XController.cs"])
        self.assertEqual(res["delta"][0]["lines"], "+1/-1")
        self.assertIn("git diff", res["delta"][0]["diff_cmd"])

        found = self.ok(["analysis", "find", "--query", "menu X"])
        self.assertEqual(found["decision"], "update_incremental")

        # refresh without body keeps the document, re-baselines hashes, bumps version
        updated = self.save("--base-version", "1", body=None, sources=())
        self.assertEqual(updated["status"], "updated")
        self.assertEqual(updated["version"], 2)
        self.assertEqual(self.check()["status"], "fresh")

    def test_doc_change_makes_stale(self) -> None:
        self.save()
        (self.project / "docs" / "spec.pdf").write_bytes(b"%PDF-1.4 v2")
        res = self.check()
        self.assertEqual(res["status"], "stale")
        self.assertEqual(res["stale_sources"][0]["kind"], "doc")
        self.assertEqual(res["delta"], [])  # no line delta for binary documents

    def test_deleted_source_is_stale(self) -> None:
        self.save()
        (self.project / "src" / "XView.cshtml").unlink()
        res = self.check()
        self.assertEqual(res["status"], "stale")
        self.assertEqual(res["stale_sources"][0]["status"], "missing")

    def test_url_source_ttl_and_online(self) -> None:
        self.save("--source", "https://example.com/spec", "--ttl-days", "7")
        res = self.check()
        self.assertEqual(res["status"], "fresh")
        self.assertEqual(res["unverified_urls"], 1)

        data = json.loads(self.sidecar().read_text(encoding="utf-8"))
        url = next(s for s in data["sources"] if s["kind"] == "url")
        url.update(retrieved_at="2020-01-01T00:00:00+00:00", etag='"v1"')
        self.sidecar().write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.check()["status"], "stale")  # past TTL

        url["retrieved_at"] = core.now_local()
        self.sidecar().write_text(json.dumps(data), encoding="utf-8")
        with mock.patch.object(analysis, "_fetch_url", return_value={"status": 200, "etag": '"v1"'}):
            self.assertEqual(self.check("--online")["status"], "fresh")
        with mock.patch.object(analysis, "_fetch_url", return_value={"status": 200, "etag": '"v2"'}):
            res = self.check("--online")
        self.assertEqual(res["status"], "stale")
        self.assertEqual(res["stale_sources"][0]["kind"], "url")

    def test_url_fetch_refuses_private_hosts_and_secret_urls(self) -> None:
        self.assertIn("error", analysis._fetch_url("http://127.0.0.1:9/x"))
        self.assertIn("error", analysis._fetch_url("http://localhost/x"))
        self.assertEqual(self.err([
            "analysis", "save", "--subject", SUBJECT, "--module", MODULE, "--body", BODY,
            "--source", "https://example.com/doc?token=abc"]), "INVALID_ARGUMENT")
        self.assertEqual(self.err([
            "analysis", "save", "--subject", SUBJECT, "--module", MODULE, "--body", BODY,
            "--source", "https://user:pw@example.com/doc"]), "INVALID_ARGUMENT")

    def test_version_conflict_and_unchanged(self) -> None:
        self.save()
        again = self.save()
        self.assertEqual(again["status"], "unchanged")
        self.assertEqual(again["version"], 1)
        code = self.err([
            "analysis", "save", "--subject", SUBJECT, "--module", MODULE, "--base-version", "5",
            "--source", "src/XView.cshtml"])
        self.assertEqual(code, "VERSION_CONFLICT")

    def test_input_validation(self) -> None:
        base = ["analysis", "save", "--subject", SUBJECT, "--module", MODULE]
        self.assertEqual(self.err([*base, "--body", "no tldr here", "--source", "src/XView.cshtml"]),
                         "INVALID_ARGUMENT")
        self.assertEqual(self.err([*base, "--body", BODY]), "INVALID_ARGUMENT")  # needs a source
        self.assertEqual(self.err([*base, "--body", BODY, "--source", "../outside.txt"]),
                         "UNSAFE_PATH")
        (self.project / ".env").write_text("SECRET=1\n")
        self.assertEqual(self.err([*base, "--body", BODY, "--source", ".env"]), "INVALID_ARGUMENT")
        self.assertEqual(self.err(["analysis", "save", "--subject", "Bad Slug", "--module", MODULE,
                                   "--body", BODY, "--source", "src/XView.cshtml"]),
                         "INVALID_ARGUMENT")
        long_tldr = "## TL;DR\n" + "\n".join(f"l{i}" for i in range(60))
        self.assertEqual(self.err([*base, "--body", long_tldr, "--source", "src/XView.cshtml"]),
                         "INVALID_ARGUMENT")
        self.assertEqual(self.err([*base, "--body", BODY, "--body-file", "x.md",
                                   "--source", "src/XView.cshtml"]), "INVALID_ARGUMENT")

    def test_unknown_module_asks_for_clarification(self) -> None:
        res = self.ok(["analysis", "save", "--subject", SUBJECT, "--module", "nope",
                       "--body", BODY, "--source", "src/XView.cshtml"])
        self.assertEqual(res["status"], "needs_clarification")
        self.assertIn(MODULE, res["available_modules"])

    def test_drop_and_merge_sources(self) -> None:
        self.save()
        merged = self.save("--drop-source", "docs/spec.pdf", body=None, sources=())
        self.assertEqual(merged["sources"], {"code": 2})
        self.assertEqual(self.check()["status"], "fresh")

    def test_context_block_carries_the_rule(self) -> None:
        self.ok(["sync", "context"])
        text = (self.project / ".ctxscribe" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("arr analysis find", text)
        self.assertLess(len(text.encode("utf-8")), 2048)

    def test_list_and_index(self) -> None:
        self.save()
        listing = self.ok(["analysis", "list", "--check"])
        self.assertEqual(listing["count"], 1)
        self.assertEqual(listing["analyses"][0]["status"], "fresh")
        idx = self.ok(["analysis", "index"])
        self.assertEqual(idx["subjects"], 1)
        text = (self.project / idx["index"]).read_text(encoding="utf-8")
        self.assertIn("menu X", text)
        self.assertNotIn("\r", text)

    def test_lock_times_out_and_stale_lock_is_reclaimed(self) -> None:
        target = self.project / "x.md"
        lock = target.with_name(".x.md.lock")
        lock.write_text("")
        with self.assertRaises(core.RouterError), analysis._locked(target, timeout=0.2):
            pass
        old = lock.stat().st_mtime - 120
        os.utime(lock, (old, old))
        with analysis._locked(target, timeout=0.5):
            pass
        self.assertFalse(lock.exists())


class AnalysisNoGitTests(AnalysisTestCase):
    use_git = False

    def test_falls_back_to_sha256(self) -> None:
        self.save()
        data = json.loads(self.sidecar().read_text(encoding="utf-8"))
        self.assertTrue(all(s["algo"] == "sha256" for s in data["sources"]))
        self.assertEqual(self.check()["status"], "fresh")
        (self.project / "src" / "XController.cs").write_text("changed\n")
        res = self.check()
        self.assertEqual(res["status"], "stale")
        self.assertEqual(res["delta"], [])


if __name__ == "__main__":
    unittest.main()
