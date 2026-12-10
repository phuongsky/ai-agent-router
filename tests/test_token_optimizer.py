from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from requirement_router import token_optimizer  # noqa: E402


class TokenOptimizerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.uto_data_dir = self.tmp_path / "uto_data"
        self.workspace = self.tmp_path / "workspace"
        self.workspace.mkdir(parents=True, exist_ok=True)
        self._env_patch = mock.patch.dict(
            os.environ,
            {"UTO_DATA_DIR": str(self.uto_data_dir), "UTO_WORKSPACES": str(self.tmp_path)},
            clear=False,
        )
        self._env_patch.start()

    def tearDown(self) -> None:
        self._env_patch.stop()
        self._tmp.cleanup()

    def test_estimate_tokens_and_estimate_input(self) -> None:
        self.assertEqual(token_optimizer.estimate_tokens(""), 0)
        self.assertEqual(token_optimizer.estimate_tokens("1234"), 1)
        self.assertEqual(token_optimizer.estimate_tokens("12345"), 2)

        text_res = token_optimizer.estimate_input(text="public class Demo {}")
        self.assertEqual(text_res["characters"], 20)
        self.assertEqual(text_res["estimated_tokens"], 5)
        self.assertFalse(text_res["exact"])

        agents_file = self.workspace / "AGENTS.md"
        agents_file.write_text("# Instructions\nAlways keep business rules safe.\n", encoding="utf-8")
        file_res = token_optimizer.estimate_input(file_path=str(agents_file))
        self.assertEqual(file_res["protected_category"], "agent-instructions")
        self.assertGreater(file_res["estimated_tokens"], 0)

        with self.assertRaises(ValueError):
            token_optimizer.estimate_input(text="", file_path="")
        with self.assertRaises(ValueError):
            token_optimizer.estimate_input(text="abc", file_path=str(agents_file))

        secret_env = self.workspace / ".env"
        secret_env.write_text("API_KEY=secret123", encoding="utf-8")
        with self.assertRaises(PermissionError):
            token_optimizer.estimate_input(file_path=str(secret_env))

        huge_file = self.workspace / "huge.txt"
        huge_file.write_bytes(b"a" * (token_optimizer.DEFAULT_TOKEN_BUDGET["max_estimate_file_bytes"] + 10))
        with self.assertRaises(ValueError):
            token_optimizer.estimate_input(file_path=str(huge_file))

    def test_optimize_output_preserves_critical_sql_and_stacks(self) -> None:
        source = "\n".join([
            "Compiling...",
            "50% built",
            "[ 75% ] linking",
            "INFO ready",
            "INFO ready",
            "",
            "",
            "ERROR database unavailable",
            "ERROR database unavailable",
            "WARNING cache miss",
            "FAIL TestCreateStudent",
            "Expected: 200",
            "Actual: 500",
            "SqlException: Msg 547, Level 16, State 0",
            "ORA-00942: table or view does not exist",
            "Transaction deadlock victim",
            "Traceback (most recent call last):",
            '  File "app.py", line 42, in run',
            "   at StudentService.AssignStudent(Int32 id)",
            "   --- End of stack trace from previous location ---",
        ])
        result, metrics = token_optimizer.optimize_output(source, "crm-app")
        lines = result.splitlines()
        self.assertEqual(lines.count("INFO ready"), 1)
        self.assertNotIn("Compiling...", lines)
        self.assertNotIn("50% built", lines)
        self.assertNotIn("[ 75% ] linking", lines)
        self.assertEqual(lines.count("ERROR database unavailable"), 2)
        for expected in (
            "WARNING cache miss",
            "FAIL TestCreateStudent",
            "Expected: 200",
            "Actual: 500",
            "SqlException: Msg 547, Level 16, State 0",
            "ORA-00942: table or view does not exist",
            "Transaction deadlock victim",
            "Traceback (most recent call last):",
            '  File "app.py", line 42, in run',
            "   at StudentService.AssignStudent(Int32 id)",
            "   --- End of stack trace from previous location ---",
        ):
            self.assertIn(expected, result)
        self.assertGreater(metrics["removed_lines"], 0)
        self.assertGreaterEqual(metrics["preserved_critical_lines"], 12)

    def test_optimize_output_empty_and_failsafe(self) -> None:
        empty_res, empty_metrics = token_optimizer.optimize_output("", "crm-app")
        self.assertEqual(empty_res, "")
        self.assertEqual(empty_metrics["reason"], "empty input")

        raw = "line one\nline two"
        with mock.patch.object(
            token_optimizer,
            "is_critical_line",
            side_effect=[False, False, True, False, False, False],
        ):
            out, met = token_optimizer.optimize_output(raw, "crm-app")
        self.assertEqual(out, raw)
        self.assertIn("fail-safe", met["reason"])

    def test_search_context_read_only_safety_and_allowlist(self) -> None:
        svc = self.workspace / "Modules" / "Students" / "StudentService.cs"
        svc.parent.mkdir(parents=True, exist_ok=True)
        svc.write_text(
            "public class StudentService {\n  public void AssignStudent() {}\n}\n",
            encoding="utf-8",
        )
        # Ignored / skipped directories and secret / binary files
        (self.workspace / ".git").mkdir()
        (self.workspace / ".git" / "AssignStudent.txt").write_text("AssignStudent", encoding="utf-8")
        (self.workspace / "node_modules").mkdir()
        (self.workspace / "node_modules" / "AssignStudent.js").write_text("AssignStudent", encoding="utf-8")
        (self.workspace / ".env").write_text("AssignStudent=secret", encoding="utf-8")
        (self.workspace / "secrets.json").write_text('{"k": "AssignStudent"}', encoding="utf-8")
        (self.workspace / "private.pem").write_text("AssignStudent", encoding="utf-8")
        (self.workspace / "bin.py").write_bytes(b"AssignStudent\x00binary")
        large_py = self.workspace / "big.py"
        large_py.write_text("AssignStudent\n" * 100_000, encoding="utf-8")

        res = token_optimizer.search_context(str(self.workspace), "AssignStudent")
        self.assertEqual(res["matches_found"], 1)
        self.assertEqual(res["results"][0]["path"], "Modules/Students/StudentService.cs")
        self.assertIn("2:   public void AssignStudent() {}", res["results"][0]["snippet"])

        glob_empty = token_optimizer.search_context(
            str(self.workspace), "AssignStudent", include_globs=["*.py"],
        )
        self.assertEqual(glob_empty["matches_found"], 0)

        with self.assertRaises(ValueError):
            token_optimizer.search_context(str(self.workspace), "   ")

        other_dir = self.tmp_path / "other"
        other_dir.mkdir()
        with mock.patch.dict(os.environ, {"UTO_WORKSPACES": str(self.workspace)}):
            inside = token_optimizer.search_context(str(self.workspace), "AssignStudent")
            self.assertEqual(inside["matches_found"], 1)
            with self.assertRaises(PermissionError):
                token_optimizer.search_context(str(other_dir), "AssignStudent")

    def test_get_memory_scopes_filtering_and_traversal_safety(self) -> None:
        mem_dir = token_optimizer.memory_dir()
        proj_file = mem_dir / "demo-crm.jsonl"
        sess_file = mem_dir / "demo-crm.session.001.jsonl"
        other_file = mem_dir / "demo-crm-extra.jsonl"

        proj_file.write_text(
            json.dumps({
                "title": "Architecture",
                "content": "Preserve Company.Framework modules",
                "tags": ["arch"],
                "updated_at": "2026-12-01T10:00:00+07:00",
            }) + "\n",
            encoding="utf-8",
        )
        sess_file.write_text(
            json.dumps({
                "title": "Session Fix",
                "content": "Resolved StudentService query timeout",
                "tags": ["bug", "sql"],
                "updated_at": "2026-12-05T09:00:00+07:00",
            }) + "\n",
            encoding="utf-8",
        )
        other_file.write_text(
            json.dumps({
                "title": "Extra Scope",
                "content": "Other memory note",
                "tags": ["extra"],
                "updated_at": "2026-12-02T09:00:00+07:00",
            }) + "\n",
            encoding="utf-8",
        )

        p_res = token_optimizer.get_memory("demo-crm", scope="project")
        self.assertEqual(p_res["count"], 1)
        self.assertEqual(p_res["items"][0]["title"], "Architecture")

        s_res = token_optimizer.get_memory("demo-crm", scope="session")
        self.assertEqual(s_res["count"], 2)
        self.assertEqual(s_res["items"][0]["title"], "Session Fix")

        a_res = token_optimizer.get_memory("demo-crm", scope="all")
        self.assertEqual(a_res["count"], 3)

        q_res = token_optimizer.get_memory("demo-crm", scope="session", query="timeout")
        self.assertEqual(q_res["count"], 1)
        self.assertEqual(q_res["items"][0]["title"], "Session Fix")

        # Traversal name sanitized & read-only for missing project
        missing = token_optimizer.get_memory("../../etc/passwd", scope="project")
        self.assertEqual(missing["count"], 0)
        self.assertEqual(Path(missing["memory_directory"]), mem_dir)
        self.assertFalse((mem_dir / "etc_passwd.jsonl").exists())

        with self.assertRaises(ValueError):
            token_optimizer.get_memory("demo-crm", scope="invalid")

    def test_get_stats_aggregation_and_project_filter(self) -> None:
        token_optimizer.optimize_output("INFO a\nINFO a\nERROR x", "proj-a")
        token_optimizer.optimize_output("INFO b\nINFO b\nERROR y", "proj-b")

        all_stats = token_optimizer.get_stats(days=30)
        self.assertEqual(all_stats["calls"], 2)
        self.assertGreaterEqual(all_stats["saved_tokens_estimate"], 0)
        self.assertTrue(any(r["tool"] == "optimize_output" for r in all_stats["by_tool"]))

        filt = token_optimizer.get_stats(days=30, project="proj-a")
        self.assertEqual(filt["calls"], 1)
        self.assertEqual(filt["project_filter"], "proj-a")

    def test_inventory_and_audit_workspace(self) -> None:
        (self.workspace / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")
        (self.workspace / "Resources.resx").write_text("<root></root>", encoding="utf-8")
        rule_yaml = (
            self.workspace / ".requirement-router" / "governance"
            / "business-rules" / "rules" / "core" / "BR-CORE-001" / "rule.yaml"
        )
        rule_yaml.parent.mkdir(parents=True, exist_ok=True)
        rule_yaml.write_text("id: BR-CORE-001\n", encoding="utf-8")
        req_md = self.workspace / ".requirement-router" / "requirements" / "students" / "student-requirement.md"
        req_md.parent.mkdir(parents=True, exist_ok=True)
        req_md.write_text("# Students Requirements\n", encoding="utf-8")
        (self.workspace / ".env.local").write_text("DB_PASS=topsecret", encoding="utf-8")
        (self.workspace / "big_code.cs").write_text("x" * 50_000, encoding="utf-8")

        inv = token_optimizer.inventory_workspace(str(self.workspace), top=10)
        self.assertEqual(inv["top_files"][0]["path"], "big_code.cs")
        self.assertEqual(inv["top_files"][0]["budget_status"], "critical")
        self.assertGreaterEqual(inv["protected_files_count"], 4)
        self.assertFalse(any(".env" in e["path"] for e in inv["top_files"]))

        aud = token_optimizer.audit_workspace(str(self.workspace))
        categories = {item["category"] for item in aud["protected_files"]}
        self.assertEqual(
            categories,
            {"agent-instructions", "localization", "business-rules", "requirements"},
        )
        self.assertEqual(aud["detected_secret_files"], [".env.local"])
        self.assertEqual([x["path"] for x in aud["oversized_files"]], ["big_code.cs"])

    def test_doctor_check(self) -> None:
        doc = token_optimizer.doctor_check(workspace=str(self.workspace))
        self.assertEqual(doc["status"], "ok")
        self.assertTrue(doc["workspace_check"]["valid"])
        for key in ("python_version", "sqlite_version", "data_home", "companions"):
            self.assertIn(key, doc)

    def test_mcp_server_uto_tools(self) -> None:
        fake_mcp = types.ModuleType("mcp")
        fake_server = types.ModuleType("mcp.server")
        fake_fastmcp_mod = types.ModuleType("mcp.server.fastmcp")

        class _FakeFastMCP:
            def __init__(self, name: str) -> None:
                self.name = name

            def tool(self):
                def _decorator(fn):
                    return fn
                return _decorator

            def run(self, transport: str = "stdio") -> None:
                return None

        fake_fastmcp_mod.FastMCP = _FakeFastMCP
        fake_server.fastmcp = fake_fastmcp_mod
        fake_mcp.server = fake_server

        saved_modules = {
            name: sys.modules.get(name)
            for name in ("mcp", "mcp.server", "mcp.server.fastmcp", "requirement_router.server")
        }
        try:
            sys.modules.pop("requirement_router.server", None)
            if "mcp.server.fastmcp" not in sys.modules:
                sys.modules["mcp"] = fake_mcp
                sys.modules["mcp.server"] = fake_server
                sys.modules["mcp.server.fastmcp"] = fake_fastmcp_mod
            from requirement_router import server as mcp_server

            est = mcp_server.uto_estimate_tokens(text="public class CRM {}")
            self.assertEqual(est["estimated_tokens"], 5)

            opt = mcp_server.uto_optimize_output("INFO a\nINFO a\nERROR boom", project="demo")
            self.assertIn("ERROR boom", opt["optimized_output"])
            self.assertEqual(opt["optimized_output"].splitlines().count("INFO a"), 1)

            cs = self.workspace / "Demo.cs"
            cs.write_text("public class DemoTarget {}", encoding="utf-8")
            srch = mcp_server.uto_search_context(str(self.workspace), "DemoTarget")
            self.assertEqual(srch["matches_found"], 1)

            mem = mcp_server.uto_get_memory("demo")
            self.assertEqual(mem["count"], 0)

            st = mcp_server.uto_get_stats(days=30, project="demo")
            self.assertGreaterEqual(st["calls"], 1)
        finally:
            for name, orig in saved_modules.items():
                if orig is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = orig


if __name__ == "__main__":
    unittest.main()
