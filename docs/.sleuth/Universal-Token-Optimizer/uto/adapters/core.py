from __future__ import annotations
import json, os, re, shutil, subprocess, sys, tempfile
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

SERVER_NAME = "uto"

@dataclass
class AgentInfo:
    id: str
    display_name: str
    detected: bool
    executable: str | None
    config_paths: list[str]
    notes: list[str]


def home() -> Path:
    return Path.home()


def local_appdata() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", str(home() / "AppData/Local")))


def command_path(name: str) -> str | None:
    return shutil.which(name)


def _exists_any(paths: list[Path]) -> bool:
    return any(p.exists() for p in paths)


def detect_agents() -> list[AgentInfo]:
    h = home()
    ant_paths = [h / ".gemini/config/mcp_config.json", h / ".gemini/antigravity", h / "AppData/Roaming/Antigravity",
                 Path(os.environ.get("LOCALAPPDATA", str(h / "AppData/Local"))) / "Programs/Antigravity/Antigravity.exe"]
    claude_paths = [h / ".claude.json", h / ".claude", h / "AppData/Roaming/Claude"]
    codex_paths = [h / ".codex/config.toml", h / ".codex"]
    ant_cmd = command_path("agy") or command_path("antigravity")
    claude_cmd = command_path("claude")
    codex_cmd = command_path("codex")
    return [
        AgentInfo("antigravity", "Antigravity IDE", bool(ant_cmd or _exists_any(ant_paths)), ant_cmd,
                  [str(h / ".gemini/config/mcp_config.json")],
                  ["Detected by CLI or known user config path.", "IDE config path is shared with Antigravity CLI; verify via MCP Servers > Manage MCP Servers > View raw config."]),
        AgentInfo("claude-code", "Claude Code", bool(claude_cmd or _exists_any(claude_paths)), claude_cmd,
                  [str(h / ".claude.json"), "<workspace>/.mcp.json"],
                  ["User/local MCP scopes are managed by `claude mcp`; project scope uses .mcp.json."]),
        AgentInfo("codex", "Codex", bool(codex_cmd or _exists_any(codex_paths)), codex_cmd,
                  [str(h / ".codex/config.toml")],
                  ["Codex CLI and IDE extension share the Codex host MCP configuration."]),
    ]


def server_command(root: Path) -> tuple[str, list[str]]:
    python = root / ".venv/Scripts/python.exe" if os.name == "nt" else root / ".venv/bin/python"
    if not python.exists():
        python = Path(sys.executable)
    return str(python), ["-m", "uto.server"]


def server_entry(root: Path) -> dict[str, Any]:
    command, args = server_command(root)
    return {"command": command, "args": args}


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("JSON root must be an object")
        return data
    except Exception as exc:
        raise ValueError(f"Cannot safely parse {path}: {exc}") from exc


def merge_json_config(path: Path, entry: dict[str, Any], key: str = "mcpServers", overwrite: bool = False) -> str:
    data = read_json(path)
    servers = data.get(key, {})
    if not isinstance(servers, dict):
        raise ValueError(f"{key} in {path} must be an object")
    if SERVER_NAME in servers and not overwrite:
        return "skipped-existing"
    servers[SERVER_NAME] = entry
    data[key] = servers
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return "written"


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_suffix(path.suffix + ".uto-backup")
        if not backup.exists():
            shutil.copy2(path, backup)
        else:
            # Keep a timestamped backup rather than overwriting the first backup.
            import datetime
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            shutil.copy2(path, path.with_suffix(path.suffix + f".{stamp}.uto-backup"))
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, path)
    except Exception:
        try: os.unlink(temp_name)
        except OSError: pass
        raise


def build_artifacts(root: Path, output_dir: Path, workspace: Path | None = None) -> dict[str, str]:
    entry = server_entry(root)
    output_dir.mkdir(parents=True, exist_ok=True)
    ant = {"mcpServers": {SERVER_NAME: entry}}
    claude = {"mcpServers": {SERVER_NAME: entry}}
    codex = '[mcp_servers.uto]\ncommand = ' + json.dumps(entry["command"]) + '\nargs = ["-m", "uto.server"]\n'
    results = {}
    for name, content in [
        ("antigravity.mcp_config.json", json.dumps(ant, ensure_ascii=False, indent=2) + "\n"),
        ("claude.project.mcp.json", json.dumps(claude, ensure_ascii=False, indent=2) + "\n"),
        ("codex.config.toml", codex),
    ]:
        target = output_dir / name
        if target.exists():
            results[name] = "existing artifact preserved"
            continue
        atomic_write(target, content)
        results[name] = str(target)
    if workspace:
        results["claude_project_target"] = str(workspace / ".mcp.json")
    return results


def _run_cli(args: list[str]) -> tuple[bool, str]:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=30, shell=False)
        msg = (p.stdout + "\n" + p.stderr).strip()
        return p.returncode == 0, msg
    except Exception as exc:
        return False, str(exc)


def apply_configs(root: Path, workspace: Path | None = None, agents: set[str] | None = None) -> dict[str, str]:
    agents = agents or {"antigravity", "claude-code", "codex"}
    entry = server_entry(root)
    report: dict[str, str] = {}
    h = home()

    if "antigravity" in agents:
        target = h / ".gemini/config/mcp_config.json"
        try:
            status = merge_json_config(target, entry)
            report["antigravity"] = f"{status}: {target}"
        except Exception as exc:
            report["antigravity"] = f"ERROR: {exc}"

    if "claude-code" in agents:
        claude = command_path("claude")
        if workspace:
            target = workspace / ".mcp.json"
            try:
                status = merge_json_config(target, entry)
                report["claude-code"] = f"project {status}: {target}; approve the project MCP when Claude Code prompts"
            except Exception as exc:
                report["claude-code"] = f"ERROR: {exc}"
        elif claude:
            # Use the official CLI to manage ~/.claude.json user scope; do not hand-edit it.
            args = [claude, "mcp", "add", "--transport", "stdio", "--scope", "user", SERVER_NAME, "--", entry["command"], *entry["args"]]
            ok, msg = _run_cli(args)
            report["claude-code"] = ("applied via Claude CLI" if ok else "CLI failed") + (f": {msg}" if msg else "")
        else:
            report["claude-code"] = "not applied: Claude CLI not found; use generated claude.project.mcp.json or install `claude` CLI"

    if "codex" in agents:
        codex = command_path("codex")
        if codex:
            args = [codex, "mcp", "add", SERVER_NAME, "--", entry["command"], *entry["args"]]
            ok, msg = _run_cli(args)
            report["codex"] = ("applied via Codex CLI" if ok else "CLI failed") + (f": {msg}" if msg else "")
        else:
            report["codex"] = "not applied: Codex CLI not found; use generated codex.config.toml fragment"
    return report


def status(root: Path) -> dict[str, Any]:
    agents = [asdict(a) for a in detect_agents()]
    cmd, args = server_command(root)
    return {"agents": agents, "uto_server": {"python": cmd, "args": args, "python_exists": Path(cmd).exists()},
            "workspace_env": os.environ.get("UTO_WORKSPACES", "(not set)")}
