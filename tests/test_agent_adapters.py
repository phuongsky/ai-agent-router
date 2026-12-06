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
        self.uto_data_dir = self.tmp_path / "uto_data"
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
                {
                    "UTO_DATA_DIR": str(self.uto_data_dir),
                    "UTO_GENERATED_DIR": str(self.generated_dir),
                    "UTO_WORKSPACES": "",
                },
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
            if cmd_args[1:3] == ["mcp", "get"]:
                return False, f"MCP server '{cmd_args[3]}' not found"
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
        # Claude: get first, add second.
        self.assertEqual(calls[0][:4], ["/usr/bin/claude", "mcp", "get", "uto"])
        self.assertEqual(
            calls[1][:7],
            ["/usr/bin/claude", "mcp", "add", "--transport", "stdio", "--scope", "user"],
        )
        # Codex: get first, add second.
        self.assertEqual(calls[2][:4], ["/usr/bin/codex", "mcp", "get", "uto"])
        self.assertEqual(calls[3][:4], ["/usr/bin/codex", "mcp", "add", "uto"])
        self.assertEqual(claude_user_cfg.read_text(encoding="utf-8"), '{"untouched": true}')

    def test_user_scope_skips_existing_and_fails_closed_on_unknown_cli_state(self) -> None:
        def fake_which(name: str) -> str | None:
            return f"/usr/bin/{name}" if name in ("claude", "codex") else None

        calls: list[list[str]] = []

        # Case 1: MCP server already exists -> skip without calling mcp add.
        def existing_run(cmd_args: list[str]) -> tuple[bool, str]:
            calls.append(cmd_args)
            return True, "Server details"

        with (
            mock.patch.object(agent_adapters, "command_path", side_effect=fake_which),
            mock.patch.object(agent_adapters, "_run_cli", side_effect=existing_run),
        ):
            result = agent_adapters.apply_configs(
                agents={"claude-code", "codex"},
                confirm=True,
            )

        self.assertIn("skipped-existing", result["claude-code"])
        self.assertIn("skipped-existing", result["codex"])
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(call[1:3] == ["mcp", "get"] for call in calls))

        # Case 2: CLI returns unknown error -> fail closed without modifying config.
        calls.clear()

        def unknown_run(cmd_args: list[str]) -> tuple[bool, str]:
            calls.append(cmd_args)
            return False, "Unable to read MCP configuration"

        with (
            mock.patch.object(agent_adapters, "command_path", side_effect=fake_which),
            mock.patch.object(agent_adapters, "_run_cli", side_effect=unknown_run),
        ):
            result = agent_adapters.apply_configs(
                agents={"claude-code", "codex"},
                confirm=True,
            )

        self.assertIn("not applied", result["claude-code"])
        self.assertIn("not applied", result["codex"])
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(call[1:3] == ["mcp", "get"] for call in calls))

    def test_apply_dry_run_makes_no_changes(self) -> None:
        ant_cfg = self.fake_home / ".gemini/config/mcp_config.json"
        ant_cfg.parent.mkdir(parents=True, exist_ok=True)
        orig_ant = json.dumps({"mcpServers": {"keep": {"command": "x"}}})
        ant_cfg.write_text(orig_ant, encoding="utf-8")

        calls: list[list[str]] = []

        def fake_which(name: str) -> str | None:
            return f"/usr/bin/{name}" if name in ("claude", "codex") else None

        def dry_run_cli(cmd_args: list[str]) -> tuple[bool, str]:
            calls.append(cmd_args)
            return False, f"MCP server '{cmd_args[3]}' not found"

        with (
            mock.patch.object(agent_adapters, "command_path", side_effect=fake_which),
            mock.patch.object(agent_adapters, "_run_cli", side_effect=dry_run_cli),
        ):
            res_user = agent_adapters.apply_configs(dry_run=True)
            res_proj = agent_adapters.apply_configs(
                workspace=self.workspace,
                agents={"claude-code"},
                dry_run=True,
            )

        self.assertTrue(res_user["antigravity"].startswith("dry-run would-write:"))
        self.assertTrue(res_user["claude-code"].startswith("dry-run would-apply via Claude CLI:"))
        self.assertTrue(res_user["codex"].startswith("dry-run would-apply via Codex CLI:"))
        self.assertTrue(res_proj["claude-code"].startswith("dry-run project would-write:"))
        self.assertEqual(ant_cfg.read_text(encoding="utf-8"), orig_ant)
        self.assertFalse(ant_cfg.with_suffix(".json.uto-backup").exists())
        self.assertFalse((self.workspace / ".mcp.json").exists())
        self.assertFalse(agent_adapters.history_log_path().exists())
        self.assertTrue(all(call[1:3] == ["mcp", "get"] for call in calls))

    def test_rollback_restores_backup_and_preserves_newer_user_servers(self) -> None:
        with self.assertRaises(ValueError):
            agent_adapters.rollback_configs(confirm=False)

        # Case A: Antigravity existing config -> apply -> rollback restores original backup
        ant_cfg = self.fake_home / ".gemini/config/mcp_config.json"
        ant_cfg.parent.mkdir(parents=True, exist_ok=True)
        orig_ant = json.dumps({"theme": "light", "mcpServers": {"other": {"command": "node"}}})
        ant_cfg.write_text(orig_ant, encoding="utf-8")

        agent_adapters.apply_configs(agents={"antigravity"}, confirm=True)
        self.assertIn("uto", json.loads(ant_cfg.read_text(encoding="utf-8"))["mcpServers"])

        rb_a = agent_adapters.rollback_configs(agents={"antigravity"}, confirm=True)
        self.assertTrue(rb_a["antigravity"].startswith("restored-backup:"))
        self.assertEqual(ant_cfg.read_text(encoding="utf-8"), orig_ant)

        # Second rollback is skipped as unmanaged (not active in history)
        rb_a2 = agent_adapters.rollback_configs(agents={"antigravity"}, confirm=True)
        self.assertTrue(rb_a2["antigravity"].startswith("skipped-unmanaged:"))

        # Case B: Brand-new file created by UTO, unchanged -> rollback deletes it cleanly
        proj_mcp = self.workspace / ".mcp.json"
        agent_adapters.apply_configs(
            workspace=self.workspace, agents={"claude-code"}, confirm=True,
        )
        self.assertTrue(proj_mcp.is_file())
        rb_b = agent_adapters.rollback_configs(
            workspace=self.workspace, agents={"claude-code"}, confirm=True,
        )
        self.assertTrue(rb_b["claude-code"].startswith("removed-created-file:"))
        self.assertFalse(proj_mcp.exists())

        # Case C: User added a new server AFTER UTO applied -> preserve newer server, remove only uto
        ant_cfg.write_text(orig_ant, encoding="utf-8")
        agent_adapters.apply_configs(agents={"antigravity"}, confirm=True)
        after_apply = json.loads(ant_cfg.read_text(encoding="utf-8"))
        after_apply["mcpServers"]["added_later"] = {"command": "deno"}
        ant_cfg.write_text(json.dumps(after_apply, indent=2), encoding="utf-8")

        rb_c_dry = agent_adapters.rollback_configs(agents={"antigravity"}, dry_run=True)
        self.assertIn("dry-run would-remove-entry:", rb_c_dry["antigravity"])
        self.assertIn("uto", json.loads(ant_cfg.read_text(encoding="utf-8"))["mcpServers"])

        rb_c = agent_adapters.rollback_configs(agents={"antigravity"}, confirm=True)
        self.assertIn("removed-entry:", rb_c["antigravity"])
        final_ant = json.loads(ant_cfg.read_text(encoding="utf-8"))
        self.assertNotIn("uto", final_ant["mcpServers"])
        self.assertIn("other", final_ant["mcpServers"])
        self.assertIn("added_later", final_ant["mcpServers"])

        # Case D: Unmanaged workspace .mcp.json (not applied by UTO) is never touched
        unmanaged_ws = self.tmp_path / "unmanaged-ws"
        unmanaged_ws.mkdir()
        (unmanaged_ws / ".mcp.json").write_text(
            json.dumps({"mcpServers": {"uto": {"command": "manual"}}}),
            encoding="utf-8",
        )
        rb_d = agent_adapters.rollback_configs(
            workspace=unmanaged_ws, agents={"claude-code"}, confirm=True,
        )
        self.assertTrue(rb_d["claude-code"].startswith("skipped-unmanaged:"))
        self.assertIn("uto", json.loads((unmanaged_ws / ".mcp.json").read_text())["mcpServers"])

        # Case E: CLI rollback for Claude user scope & Codex (get -> remove)
        cli_calls: list[list[str]] = []

        def fake_which(name: str) -> str | None:
            return f"/usr/bin/{name}" if name in ("claude", "codex") else None

        def cli_apply_then_remove(cmd_args: list[str]) -> tuple[bool, str]:
            cli_calls.append(cmd_args)
            if cmd_args[1:3] == ["mcp", "get"]:
                # Missing before add (len <= 2 calls), exists during rollback (len >= 5 calls)
                if len(cli_calls) <= 4:
                    return False, "not found"
                return True, "exists"
            return True, "ok"

        with (
            mock.patch.object(agent_adapters, "command_path", side_effect=fake_which),
            mock.patch.object(agent_adapters, "_run_cli", side_effect=cli_apply_then_remove),
        ):
            agent_adapters.apply_configs(agents={"claude-code", "codex"}, confirm=True)
            rb_e_dry = agent_adapters.rollback_configs(
                agents={"claude-code", "codex"}, dry_run=True,
            )
            self.assertIn("dry-run would-remove via Claude CLI", rb_e_dry["claude-code"])
            self.assertIn("dry-run would-remove via Codex CLI", rb_e_dry["codex"])

            rb_e = agent_adapters.rollback_configs(
                agents={"claude-code", "codex"}, confirm=True,
            )
        self.assertIn("rolled back via Claude CLI", rb_e["claude-code"])
        self.assertIn("rolled back via Codex CLI", rb_e["codex"])
        self.assertEqual(cli_calls[-3], ["/usr/bin/claude", "mcp", "remove", "--scope", "user", "uto"])
        self.assertEqual(cli_calls[-1], ["/usr/bin/codex", "mcp", "remove", "uto"])

    def test_rollback_preserves_uto_entry_modified_by_user(self) -> None:
        target = self.fake_home / ".gemini/config/mcp_config.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps({"mcpServers": {"other": {"command": "node"}}}),
            encoding="utf-8",
        )

        applied = agent_adapters.apply_configs(agents={"antigravity"}, confirm=True)
        self.assertTrue(applied["antigravity"].startswith("written:"))

        # Simulate a user intentionally editing the UTO command after install.
        current = json.loads(target.read_text(encoding="utf-8"))
        current["mcpServers"]["uto"]["command"] = "my-custom-uto-launcher"
        target.write_text(json.dumps(current, indent=2), encoding="utf-8")

        rollback = agent_adapters.rollback_configs(agents={"antigravity"}, confirm=True)
        self.assertIn("skipped-modified-entry:", rollback["antigravity"])
        final_data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(final_data["mcpServers"]["uto"]["command"], "my-custom-uto-launcher")
        self.assertIn("other", final_data["mcpServers"])

    def test_adapter_status_and_standalone_main(self) -> None:
        st = agent_adapters.adapter_status(use_uvx=True)
        self.assertEqual(len(st["agents"]), 3)
        self.assertEqual(st["uto_server"]["command"], "uvx")
        self.assertEqual(st["generated_configs_dir"], str(self.generated_dir))
        self.assertEqual(st["history_log"], str(self.uto_data_dir / "adapter-history.jsonl"))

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
