"""Universal Agent Adapter (UTO v1.2) — safe auto-detection and MCP config management."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SERVER_NAME = "uto"
SUPPORTED_AGENTS = ("antigravity", "claude-code", "codex")
UVX_GIT_SPEC = "git+https://github.com/phuongsky/ai-agent-router"


@dataclass
class AgentInfo:
    """Detection metadata for a supported AI Agent IDE / CLI."""

    id: str
    display_name: str
    detected: bool
    executable: str | None
    config_paths: list[str]
    notes: list[str]


def home() -> Path:
    """Return user home directory."""
    return Path.home()


def local_appdata() -> Path:
    """Return Windows LOCALAPPDATA path (or POSIX local fallback)."""
    return Path(os.environ.get("LOCALAPPDATA", str(home() / "AppData/Local")))


def default_generated_dir() -> Path:
    """Return directory for generated non-destructive MCP config artifacts."""
    override = os.environ.get("UTO_GENERATED_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    data_dir = os.environ.get("UTO_DATA_DIR", "").strip()
    if data_dir:
        return Path(data_dir).expanduser().resolve().parent / "generated-configs"
    return local_appdata() / "UTO" / "generated-configs"


def command_path(name: str) -> str | None:
    """Locate an executable on PATH."""
    return shutil.which(name)


def repo_root() -> Path:
    """Return repository root directory."""
    return Path(__file__).resolve().parents[2]


def _exists_any(paths: list[Path]) -> bool:
    return any(p.exists() for p in paths)


def _validate_server_name(server_name: str) -> str:
    clean = server_name.strip()
    if not clean or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", clean):
        raise ValueError(
            "server_name must be 1-64 characters of letters, digits, dot, underscore, or hyphen."
        )
    return clean


def detect_agents() -> list[AgentInfo]:
    """Detect Antigravity, Claude Code, and Codex via PATH executables and config paths."""
    h = home()
    la = local_appdata()
    ant_paths = [
        h / ".gemini/config/mcp_config.json",
        h / ".gemini/antigravity",
        h / "AppData/Roaming/Antigravity",
        la / "Programs/Antigravity/Antigravity.exe",
    ]
    claude_paths = [
        h / ".claude.json",
        h / ".claude",
        h / "AppData/Roaming/Claude",
    ]
    codex_paths = [
        h / ".codex/config.toml",
        h / ".codex",
    ]
    ant_cmd = command_path("agy") or command_path("antigravity")
    claude_cmd = command_path("claude")
    codex_cmd = command_path("codex")
    return [
        AgentInfo(
            id="antigravity",
            display_name="Antigravity IDE",
            detected=bool(ant_cmd or _exists_any(ant_paths)),
            executable=ant_cmd,
            config_paths=[str(h / ".gemini/config/mcp_config.json")],
            notes=[
                "Detected by CLI or known user config path.",
                "IDE config path is shared with Antigravity CLI; verify via "
                "MCP Servers > Manage MCP Servers > View raw config.",
            ],
        ),
        AgentInfo(
            id="claude-code",
            display_name="Claude Code",
            detected=bool(claude_cmd or _exists_any(claude_paths)),
            executable=claude_cmd,
            config_paths=[str(h / ".claude.json"), "<workspace>/.mcp.json"],
            notes=[
                "User/local MCP scopes are managed by `claude mcp`; "
                "project scope uses .mcp.json.",
            ],
        ),
        AgentInfo(
            id="codex",
            display_name="Codex",
            detected=bool(codex_cmd or _exists_any(codex_paths)),
            executable=codex_cmd,
            config_paths=[str(h / ".codex/config.toml")],
            notes=[
                "Codex CLI and IDE extension share the Codex host MCP configuration.",
            ],
        ),
    ]


def server_command(root: Path | None = None, use_uvx: bool = False) -> tuple[str, list[str]]:
    """Build command + args tuple to invoke the integrated UTO/ARR MCP server."""
    if use_uvx:
        return "uvx", ["--from", UVX_GIT_SPEC, "arr-mcp"]
    base = root if root is not None else repo_root()
    python = (
        base / ".venv/Scripts/python.exe"
        if os.name == "nt"
        else base / ".venv/bin/python"
    )
    if not python.exists():
        python = Path(sys.executable)
    return str(python), ["-m", "requirement_router.server"]


def server_entry(
    root: Path | None = None,
    use_uvx: bool = False,
    workspaces: str | None = None,
) -> dict[str, Any]:
    """Build MCP server configuration entry, optionally including UTO_WORKSPACES."""
    command, args = server_command(root, use_uvx=use_uvx)
    entry: dict[str, Any] = {"command": command, "args": args}
    ws_val = (
        workspaces.strip()
        if workspaces is not None
        else os.environ.get("UTO_WORKSPACES", "").strip()
    )
    if ws_val:
        entry["env"] = {"UTO_WORKSPACES": ws_val}
    return entry


def read_json(path: Path) -> dict[str, Any]:
    """Read a JSON object from disk, failing closed on malformed JSON or non-object roots."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("JSON root must be an object")
        return data
    except Exception as exc:
        raise ValueError(f"Cannot safely parse {path}: {exc}") from exc


def atomic_write(path: Path, content: str) -> None:
    """Create a preserved backup if path exists, then atomically replace file content."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_suffix(path.suffix + ".uto-backup")
        if not backup.exists():
            shutil.copy2(path, backup)
        else:
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            stamped = path.with_suffix(path.suffix + f".{stamp}.uto-backup")
            if stamped.exists():
                us_stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                stamped = path.with_suffix(path.suffix + f".{us_stamp}.uto-backup")
            shutil.copy2(path, stamped)
    fd, temp_name = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def merge_json_config(
    path: Path,
    entry: dict[str, Any],
    key: str = "mcpServers",
    overwrite: bool = False,
    server_name: str = SERVER_NAME,
) -> str:
    """Merge an MCP server entry into a JSON config file without removing existing servers."""
    clean_name = _validate_server_name(server_name)
    data = read_json(path)
    servers = data.get(key, {})
    if not isinstance(servers, dict):
        raise ValueError(f"{key} in {path} must be an object")
    if clean_name in servers and not overwrite:
        return "skipped-existing"
    servers[clean_name] = entry
    data[key] = servers
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return "written"


def render_codex_toml(entry: dict[str, Any], server_name: str = SERVER_NAME) -> str:
    """Render and validate a Codex TOML mcp_servers fragment using stdlib tomllib."""
    clean_name = _validate_server_name(server_name)
    toml_key = clean_name if re.fullmatch(r"[A-Za-z0-9_-]+", clean_name) else json.dumps(clean_name)
    lines = [
        f"[mcp_servers.{toml_key}]",
        f"command = {json.dumps(entry['command'])}",
        f"args = {json.dumps(entry['args'])}",
    ]
    env_map = entry.get("env")
    if isinstance(env_map, dict) and env_map:
        lines.append("")
        lines.append(f"[mcp_servers.{toml_key}.env]")
        for k, v in env_map.items():
            key_str = k if re.fullmatch(r"[A-Za-z0-9_-]+", str(k)) else json.dumps(str(k))
            lines.append(f"{key_str} = {json.dumps(str(v))}")
    rendered = "\n".join(lines) + "\n"
    tomllib.loads(rendered)
    return rendered


def build_artifacts(
    root: Path | None = None,
    output_dir: Path | None = None,
    workspace: Path | None = None,
    use_uvx: bool = False,
    server_name: str = SERVER_NAME,
) -> dict[str, str]:
    """Generate separate Antigravity, Claude Code, and Codex config fragments idempotently."""
    clean_name = _validate_server_name(server_name)
    out = output_dir if output_dir is not None else default_generated_dir()
    out.mkdir(parents=True, exist_ok=True)
    entry = server_entry(root, use_uvx=use_uvx)
    ant_payload = {"mcpServers": {clean_name: entry}}
    claude_payload = {"mcpServers": {clean_name: entry}}
    codex_toml = render_codex_toml(entry, server_name=clean_name)

    results: dict[str, str] = {}
    artifacts = [
        ("antigravity.mcp_config.json", json.dumps(ant_payload, ensure_ascii=False, indent=2) + "\n"),
        ("claude.project.mcp.json", json.dumps(claude_payload, ensure_ascii=False, indent=2) + "\n"),
        ("codex.config.toml", codex_toml),
    ]
    for name, content in artifacts:
        target = out / name
        if target.exists():
            results[name] = "existing artifact preserved"
            continue
        atomic_write(target, content)
        results[name] = str(target)

    if workspace is not None:
        results["claude_project_target"] = str(workspace / ".mcp.json")
    results["output_dir"] = str(out)
    return results


def _run_cli(args: list[str]) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=30,
            shell=False,
            check=False,
        )
        msg = (proc.stdout + "\n" + proc.stderr).strip()
        return proc.returncode == 0, msg
    except Exception as exc:
        return False, str(exc)


def apply_configs(
    root: Path | None = None,
    workspace: Path | None = None,
    agents: set[str] | None = None,
    confirm: bool = False,
    use_uvx: bool = False,
    server_name: str = SERVER_NAME,
) -> dict[str, str]:
    """Safely apply MCP config to selected agents after explicit confirmation."""
    if not confirm:
        raise ValueError("apply changes nothing without --confirm. Review generated configs first.")
    clean_name = _validate_server_name(server_name)
    if workspace is not None and not workspace.is_dir():
        raise ValueError(f"--workspace must be an existing directory: {workspace}")

    target_agents = set(agents) if agents else set(SUPPORTED_AGENTS)
    unknown = target_agents - set(SUPPORTED_AGENTS)
    if unknown:
        raise ValueError(f"Unsupported agent(s): {', '.join(sorted(unknown))}")

    entry = server_entry(root, use_uvx=use_uvx)
    report: dict[str, str] = {}
    h = home()

    if "antigravity" in target_agents:
        target = h / ".gemini/config/mcp_config.json"
        try:
            st = merge_json_config(target, entry, server_name=clean_name)
            report["antigravity"] = f"{st}: {target}"
        except Exception as exc:
            report["antigravity"] = f"ERROR: {exc}"

    if "claude-code" in target_agents:
        claude = command_path("claude")
        if workspace is not None:
            target = workspace / ".mcp.json"
            try:
                st = merge_json_config(target, entry, server_name=clean_name)
                report["claude-code"] = (
                    f"project {st}: {target}; approve the project MCP when Claude Code prompts"
                )
            except Exception as exc:
                report["claude-code"] = f"ERROR: {exc}"
        elif claude:
            # Delegate user scope to official Claude CLI rather than hand-editing ~/.claude.json.
            cmd_args = [
                claude, "mcp", "add", "--transport", "stdio", "--scope", "user",
                clean_name, "--", entry["command"], *entry["args"],
            ]
            ok, msg = _run_cli(cmd_args)
            base_msg = "applied via Claude CLI" if ok else "CLI failed"
            report["claude-code"] = base_msg + (f": {msg}" if msg else "")
        else:
            report["claude-code"] = (
                "not applied: Claude CLI not found; use generated claude.project.mcp.json "
                "or install `claude` CLI"
            )

    if "codex" in target_agents:
        codex = command_path("codex")
        if codex:
            cmd_args = [codex, "mcp", "add", clean_name, "--", entry["command"], *entry["args"]]
            ok, msg = _run_cli(cmd_args)
            base_msg = "applied via Codex CLI" if ok else "CLI failed"
            report["codex"] = base_msg + (f": {msg}" if msg else "")
        else:
            report["codex"] = (
                "not applied: Codex CLI not found; use generated codex.config.toml fragment"
            )

    return report


def adapter_status(root: Path | None = None, use_uvx: bool = False) -> dict[str, Any]:
    """Return detected agents, resolved MCP server command, and adapter paths."""
    agents = [asdict(a) for a in detect_agents()]
    cmd, args = server_command(root, use_uvx=use_uvx)
    cmd_exists = (command_path(cmd) is not None) if use_uvx else Path(cmd).exists()
    ws_env = os.environ.get("UTO_WORKSPACES", "").strip()
    return {
        "agents": agents,
        "uto_server": {
            "command": cmd,
            "args": args,
            "command_exists": cmd_exists,
        },
        "generated_configs_dir": str(default_generated_dir()),
        "workspace_env": ws_env or "(not set)",
    }


def main(argv: list[str] | None = None) -> int:
    """Standalone CLI entrypoint for uto-adapter / scripts/uto-adapter.ps1."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        prog="uto-adapter",
        description="Detect agents and generate/apply UTO MCP configuration safely",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("detect", help="Detect Antigravity, Claude Code, and Codex")

    gen = sub.add_parser("generate", help="Generate separate config snippets without editing IDE")
    gen.add_argument("--output", type=Path, default=None, help="Output directory for fragments")
    gen.add_argument("--workspace", type=Path, default=None, help="Optional workspace path")
    gen.add_argument("--uvx", action="store_true", help="Emit uvx --from ... arr-mcp entry")
    gen.add_argument("--server-name", default=SERVER_NAME, help="MCP server key name")

    app = sub.add_parser(
        "apply",
        help="Merge into supported IDE config without overwriting existing servers",
    )
    app.add_argument("--workspace", type=Path, default=None, help="Claude Code .mcp.json root")
    app.add_argument(
        "--agent",
        choices=list(SUPPORTED_AGENTS),
        action="append",
        help="Target agent(s) (repeatable)",
    )
    app.add_argument("--confirm", action="store_true", help="Required to write config changes")
    app.add_argument("--uvx", action="store_true", help="Use uvx --from ... arr-mcp entry")
    app.add_argument("--server-name", default=SERVER_NAME, help="MCP server key name")

    st = sub.add_parser("status", help="Show detected agents and UTO runtime")
    st.add_argument("--uvx", action="store_true", help="Inspect uvx command mode")

    args = parser.parse_args(argv)
    root = repo_root()

    if args.command == "detect":
        payload: Any = [asdict(a) for a in detect_agents()]
    elif args.command == "generate":
        payload = build_artifacts(
            root=root,
            output_dir=args.output,
            workspace=args.workspace,
            use_uvx=args.uvx,
            server_name=args.server_name,
        )
    elif args.command == "apply":
        if not args.confirm:
            parser.error(
                "apply changes nothing without --confirm. Review with `uto-adapter generate` first."
            )
        if args.workspace is not None and not args.workspace.is_dir():
            parser.error("--workspace must be an existing directory")
        payload = apply_configs(
            root=root,
            workspace=args.workspace,
            agents=set(args.agent) if args.agent else None,
            confirm=True,
            use_uvx=args.uvx,
            server_name=args.server_name,
        )
    else:
        payload = adapter_status(root=root, use_uvx=args.uvx)

    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
