from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from requirement_router import agent_adapters  # noqa: E402


class AgentAdaptersTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.fake_home = self.tmp_path / "home"
        self.fake_localappdata = self.tmp_path / "localappdata"
        self.generated_dir = self.tmp_path / "generated-configs"
        self.workspace = self.tmp_path / "crm-workspace"
        self.fake_home.mkdir(parents=True, exist_ok=True)
        self.fake_localappdata.mkdir(parents=True, exist_ok=True)
        self.workspace.mkdir(parents=True, exist_ok=True)

        self._patches = [
            mock.patch.object(agent_adapters, "home", return_value=self.fake_home),
            mock.patch.object(
                agent_adapters, "local_appdata", return_value=self.fake_localappdata,
            ),
            mock.patch.dict(
                os.environ,
                {"UTO_GENERATED_DIR": str(self.generated_dir), "UTO_WORKSPACES": ""},
                clear=False,
            ),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self) -> None:
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def test_detect_agents_paths_and_executables(self) -> None:
        (self.fake_home / ".gemini/config").mkdir(parents=True, exist_ok=True)
        (self.fake_home / ".gemini/config/mcp_config.json").write_text("{}", encoding="utf-8")
        (self.fake_home / ".codex").mkdir(parents=True, exist_ok=True)

        def fake_which(name: str) -> str | None:
            return "C:\\bin\\claude.exe" if name == "claude" else None

        with mock.patch.object(agent_adapters, "command_path", side_effect=fake_which):
            found = {a.id: a for a in agent_adapters.detect_agents()}

        self.assertTrue(found["antigravity"].detected)
        self.assertIsNone(found["antigravity"].executable)
        self.assertTrue(found["claude-code"].detected)
        self.assertEqual(found["claude-code"].executable, "C:\\bin\\claude.exe")
        self.assertTrue(found["codex"].detected)

    def test_json_merge_preserves_existing_servers_and_backups(self) -> None:
        target = self.tmp_path / "mcp_config.json"
        target.write_text(
            json.dumps({"theme": "dark", "mcpServers": {"other": {"command": "node"}}}),
            encoding="utf-8",
        )
        res1 = agent_adapters.merge_json_config(
            target,
            {"command": "python", "args": ["-m", "requirement_router.server"]},
        )
        self.assertEqual(res1, "written")
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(data["theme"], "dark")
        self.assertIn("other", data["mcpServers"])
        self.assertIn("uto", data["mcpServers"])
        first_backup = target.with_suffix(".json.uto-backup")
        self.assertTrue(first_backup.exists())

        res2 = agent_adapters.merge_json_config(
            target,
            {"command": "python2", "args": ["-m", "requirement_router.server"]},
            overwrite=True,
        )
        self.assertEqual(res2, "written")
        stamped_backups = list(self.tmp_path.glob("mcp_config.json.*.uto-backup"))
        self.assertEqual(len(stamped_backups), 1)
        self.assertIn('"other"', first_backup.read_text(encoding="utf-8"))

    def test_existing_uto_is_not_overwritten(self) -> None:
        target = self.tmp_path / "mcp_config.json"
        original = {"mcpServers": {"uto": {"command": "custom-python", "args": ["custom"]}}}
        target.write_text(json.dumps(original), encoding="utf-8")
        res = agent_adapters.merge_json_config(target, {"command": "python", "args": []})
        self.assertEqual(res, "skipped-existing")
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), original)

    def test_malformed_json_and_invalid_root_fail_closed(self) -> None:
        target = self.tmp_path / "mcp_config.json"
        target.write_text("{broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            agent_adapters.merge_json_config(target, {"command": "python", "args": []})
        self.assertEqual(target.read_text(encoding="utf-8"), "{broken")

        target.write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            agent_adapters.merge_json_config(target, {"command": "python", "args": []})

        target.write_text('{"mcpServers": []}', encoding="utf-8")
        with self.assertRaises(ValueError):
            agent_adapters.merge_json_config(target, {"command": "python", "args": []})

    def test_build_artifacts_separate_idempotent_and_valid_toml(self) -> None:
        fake_root = self.tmp_path / "repo-root"
        py_rel = ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"
        py_bin = fake_root / py_rel
        py_bin.parent.mkdir(parents=True, exist_ok=True)
        py_bin.write_text("", encoding="utf-8")

        first = agent_adapters.build_artifacts(
            root=fake_root,
            output_dir=self.generated_dir,
            workspace=self.workspace,
        )
        second = agent_adapters.build_artifacts(
            root=fake_root,
            output_dir=self.generated_dir,
        )

        self.assertIn("antigravity.mcp_config.json", first)
        self.assertIn("claude.project.mcp.json", first)
        self.assertIn("codex.config.toml", first)
        self.assertEqual(first["claude_project_target"], str(self.workspace / ".mcp.json"))
        self.assertEqual(second["antigravity.mcp_config.json"], "existing artifact preserved")
        self.assertEqual(second["codex.config.toml"], "existing artifact preserved")

        ant_json = json.loads(
            (self.generated_dir / "antigravity.mcp_config.json").read_text(encoding="utf-8"),
        )
        self.assertEqual(ant_json["mcpServers"]["uto"]["command"], str(py_bin))
        self.assertEqual(ant_json["mcpServers"]["uto"]["args"], ["-m", "requirement_router.server"])

        codex_text = (self.generated_dir / "codex.config.toml").read_text(encoding="utf-8")
        parsed_toml = tomllib.loads(codex_text)
        self.assertEqual(parsed_toml["mcp_servers"]["uto"]["command"], str(py_bin))
        self.assertEqual(
            parsed_toml["mcp_servers"]["uto"]["args"],
            ["-m", "requirement_router.server"],
        )

    def test_build_artifacts_uvx_and_workspace_env(self) -> None:
        out = self.tmp_path / "uvx-out"
        with mock.patch.dict(os.environ, {"UTO_WORKSPACES": "D:\\Work;D:\\CRM"}):
            agent_adapters.build_artifacts(output_dir=out, use_uvx=True)

        claude_json = json.loads((out / "claude.project.mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(claude_json["mcpServers"]["uto"]["command"], "uvx")
        self.assertEqual(
            claude_json["mcpServers"]["uto"]["env"]["UTO_WORKSPACES"],
            "D:\\Work;D:\\CRM",
        )
        parsed_toml = tomllib.loads((out / "codex.config.toml").read_text(encoding="utf-8"))
        self.assertEqual(
            parsed_toml["mcp_servers"]["uto"]["env"]["UTO_WORKSPACES"],
            "D:\\Work;D:\\CRM",
        )

    def test_apply_requires_confirm_and_validates_inputs(self) -> None:
        with self.assertRaises(ValueError):
            agent_adapters.apply_configs(confirm=False)
        with self.assertRaises(ValueError):
            agent_adapters.apply_configs(agents={"unknown-agent"}, confirm=True)
        with self.assertRaises(ValueError):
            agent_adapters.apply_configs(
                workspace=self.tmp_path / "does-not-exist",
                confirm=True,
            )

    def test_apply_antigravity_claude_and_codex_safely(self) -> None:
        ant_cfg = self.fake_home / ".gemini/config/mcp_config.json"
        ant_cfg.parent.mkdir(parents=True, exist_ok=True)
        ant_cfg.write_text(json.dumps({"mcpServers": {"keep": {"command": "x"}}}), encoding="utf-8")
        claude_user_cfg = self.fake_home / ".claude.json"
        claude_user_cfg.write_text('{"untouched": true}', encoding="utf-8")

        with mock.patch.object(agent_adapters, "command_path", return_value=None):
            res_missing = agent_adapters.apply_configs(
                agents={"antigravity", "claude-code", "codex"},
                confirm=True,
            )
            self.assertTrue(res_missing["antigravity"].startswith("written:"))
            self.assertIn("not applied: Claude CLI not found", res_missing["claude-code"])
            self.assertIn("not applied: Codex CLI not found", res_missing["codex"])

        ant_data = json.loads(ant_cfg.read_text(encoding="utf-8"))
        self.assertIn("keep", ant_data["mcpServers"])
        self.assertIn("uto", ant_data["mcpServers"])
        self.assertEqual(claude_user_cfg.read_text(encoding="utf-8"), '{"untouched": true}')

        # Project scope for Claude Code writes <workspace>/.mcp.json and skips Antigravity repeat
        res_proj = agent_adapters.apply_configs(
            workspace=self.workspace,
            agents={"antigravity", "claude-code"},
            confirm=True,
        )
        self.assertTrue(res_proj["antigravity"].startswith("skipped-existing:"))
        self.assertIn("project written:", res_proj["claude-code"])
        proj_mcp = json.loads((self.workspace / ".mcp.json").read_text(encoding="utf-8"))
        self.assertIn("uto", proj_mcp["mcpServers"])
        self.assertEqual(claude_user_cfg.read_text(encoding="utf-8"), '{"untouched": true}')

        # User-scope CLI delegation for Claude Code & Codex
        calls: list[list[str]] = []

        def fake_which(name: str) -> str | None:
            return f"/usr/bin/{name}" if name in ("claude", "codex") else None

        def fake_run(cmd_args: list[str]) -> tuple[bool, str]:
            calls.append(cmd_args)
            return True, "Added"

        with (
            mock.patch.object(agent_adapters, "command_path", side_effect=fake_which),
            mock.patch.object(agent_adapters, "_run_cli", side_effect=fake_run),
        ):
            res_cli = agent_adapters.apply_configs(
                agents={"claude-code", "codex"},
                confirm=True,
            )
        self.assertTrue(res_cli["claude-code"].startswith("applied via Claude CLI"))
        self.assertTrue(res_cli["codex"].startswith("applied via Codex CLI"))
        self.assertEqual(calls[0][:7], ["/usr/bin/claude", "mcp", "add", "--transport", "stdio", "--scope", "user"])
        self.assertEqual(calls[1][:4], ["/usr/bin/codex", "mcp", "add", "uto"])
        self.assertEqual(claude_user_cfg.read_text(encoding="utf-8"), '{"untouched": true}')

    def test_adapter_status_and_standalone_main(self) -> None:
        st = agent_adapters.adapter_status(use_uvx=True)
        self.assertEqual(len(st["agents"]), 3)
        self.assertEqual(st["uto_server"]["command"], "uvx")
        self.assertEqual(st["generated_configs_dir"], str(self.generated_dir))

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = agent_adapters.main(["detect"])
        self.assertEqual(rc, 0)
        detected_list = json.loads(buf.getvalue())
        self.assertEqual([item["id"] for item in detected_list], ["antigravity", "claude-code", "codex"])

        gen_out = self.tmp_path / "cli-gen"
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            rc2 = agent_adapters.main(["generate", "--output", str(gen_out)])
        self.assertEqual(rc2, 0)
        gen_payload = json.loads(buf2.getvalue())
        self.assertTrue(Path(gen_payload["codex.config.toml"]).is_file())


if __name__ == "__main__":
    unittest.main()
