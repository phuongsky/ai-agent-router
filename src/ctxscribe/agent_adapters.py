"""Universal Agent Adapter (UTO v1.3) — safe auto-detection, apply, dry-run, and rollback."""

from __future__ import annotations

import argparse
import datetime
import hashlib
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

from ._paths import resolve_data_path

SERVER_NAME = "uto"
SUPPORTED_AGENTS = ("antigravity", "claude-code", "codex")
UVX_GIT_SPEC = "git+https://github.com/phuongsky/ctxaiscribe"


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
    """Return the Windows-style LOCALAPPDATA path (used only to detect Windows app installs)."""
    return Path(os.environ.get("LOCALAPPDATA", str(home() / "AppData/Local")))


def default_generated_dir() -> Path:
    """Return directory for generated non-destructive MCP config artifacts."""
    override = os.environ.get("UTO_GENERATED_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    data_dir = os.environ.get("UTO_DATA_DIR", "").strip()
    if data_dir:
        return Path(data_dir).expanduser().resolve().parent / "generated-configs"
    return resolve_data_path("UTO", "generated-configs")


def history_log_path() -> Path:
    """Return path to the local UTO adapter audit journal (adapter-history.jsonl).

    An existing journal at the legacy POSIX location stays in use so rollback still sees it.
    """
    data_dir = os.environ.get("UTO_DATA_DIR", "").strip()
    if data_dir:
        return Path(data_dir).expanduser().resolve() / "adapter-history.jsonl"
    return resolve_data_path("UTO", "data", "adapter-history.jsonl")


def _file_sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json_value_sha256(value: Any) -> str:
    """Hash a JSON-compatible value independent of object key ordering."""
    payload = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _append_history(record: dict[str, Any]) -> None:
    log_path = history_log_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(record)
    entry.setdefault(
        "timestamp",
        datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
    )
    with log_path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _load_history() -> list[dict[str, Any]]:
    log_path = history_log_path()
    if not log_path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    try:
        for raw in log_path.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            item = json.loads(raw)
            if isinstance(item, dict):
                entries.append(item)
    except (OSError, json.JSONDecodeError):
        return entries
    return entries


def _latest_managed_apply(
    agent: str,
    server_name: str,
    target_key: str,
) -> dict[str, Any] | None:
    """Return latest active UTO-managed apply record for target, or None if unmanaged/rolled back."""
    for item in reversed(_load_history()):
        if (
            item.get("agent") == agent
            and item.get("server_name") == server_name
            and item.get("target") == target_key
        ):
            if item.get("action") == "apply" and item.get("outcome") == "applied":
                return item
            if item.get("action") == "rollback":
                return None
    return None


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
                ("IDE config path is shared with Antigravity CLI; verify via "
                "MCP Servers > Manage MCP Servers > View raw config."),
            ],
        ),
        AgentInfo(
            id="claude-code",
            display_name="Claude Code",
            detected=bool(claude_cmd or _exists_any(claude_paths)),
            executable=claude_cmd,
            config_paths=[str(h / ".claude.json"), "<workspace>/.mcp.json"],
            notes=[
                ("User/local MCP scopes are managed by `claude mcp`; "
                "project scope uses .mcp.json."),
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
    return str(python), ["-m", "ctxscribe.server"]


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
            raise ValueError("JSON root must be an object")  # noqa: TRY004
        return data
    except Exception as exc:
        raise ValueError(f"Cannot safely parse {path}: {exc}") from exc


def atomic_write(path: Path, content: str) -> Path | None:
    """Create a preserved backup if path exists, atomically replace file, and return backup path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    created_backup: Path | None = None
    if path.exists():
        backup = path.with_suffix(path.suffix + ".uto-backup")
        if not backup.exists():
            shutil.copy2(path, backup)
            created_backup = backup
        else:
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            stamped = path.with_suffix(path.suffix + f".{stamp}.uto-backup")
            if stamped.exists():
                us_stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                stamped = path.with_suffix(path.suffix + f".{us_stamp}.uto-backup")
            shutil.copy2(path, stamped)
            created_backup = stamped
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
    return created_backup


def _atomic_copy_restore(src_backup: Path, target: Path) -> None:
    """Atomically restore target file bytes from src_backup."""
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = src_backup.read_bytes()
    fd, temp_name = tempfile.mkstemp(
        prefix=target.name + ".",
        suffix=".tmp",
        dir=str(target.parent),
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, target)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def _merge_json_with_meta(
    path: Path,
    entry: dict[str, Any],
    key: str = "mcpServers",
    overwrite: bool = False,
    server_name: str = SERVER_NAME,
    dry_run: bool = False,
) -> tuple[str, Path | None]:
    clean_name = _validate_server_name(server_name)
    data = read_json(path)
    servers = data.get(key, {})
    if not isinstance(servers, dict):
        raise ValueError(f"{key} in {path} must be an object")  # noqa: TRY004
    if clean_name in servers and not overwrite:
        return "skipped-existing", None
    if dry_run:
        return "would-write", None
    servers[clean_name] = entry
    data[key] = servers
    backup_path = atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return "written", backup_path


def merge_json_config(
    path: Path,
    entry: dict[str, Any],
    key: str = "mcpServers",
    overwrite: bool = False,
    server_name: str = SERVER_NAME,
) -> str:
    """Merge an MCP server entry into a JSON config file without removing existing servers."""
    status, _ = _merge_json_with_meta(
        path,
        entry,
        key=key,
        overwrite=overwrite,
        server_name=server_name,
        dry_run=False,
    )
    return status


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
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def _cli_server_state(cli: str, server_name: str) -> tuple[str, str]:
    """Inspect an MCP server without changing host configuration.

    Returns ``exists``, ``missing`` or ``unknown``.
    Only an explicit not-found response is safe to install.
    Ambiguous errors fail closed.
    """
    ok, msg = _run_cli([cli, "mcp", "get", server_name])
    if ok:
        return "exists", msg

    not_found_patterns = (
        r"\bnot found\b",
        r"\bdoes not exist\b",
        r"\bno such (?:mcp )?server\b",
        r"\bnot configured\b",
        r"\bunknown server\b",
    )
    if any(re.search(pattern, msg, flags=re.IGNORECASE) for pattern in not_found_patterns):
        return "missing", msg

    return "unknown", msg


def apply_configs(
    root: Path | None = None,
    workspace: Path | None = None,
    agents: set[str] | None = None,
    confirm: bool = False,
    dry_run: bool = False,
    use_uvx: bool = False,
    server_name: str = SERVER_NAME,
) -> dict[str, str]:
    """Safely apply MCP config to selected agents after explicit confirmation (or dry-run)."""
    if not confirm and not dry_run:
        raise ValueError(
            "apply changes nothing without --confirm (or use --dry-run to preview)."
        )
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
    prefix = "dry-run " if dry_run else ""

    if "antigravity" in target_agents:
        target = h / ".gemini/config/mcp_config.json"
        existed_before = target.exists()
        try:
            st, backup_path = _merge_json_with_meta(
                target, entry, server_name=clean_name, dry_run=dry_run,
            )
            if dry_run:
                report["antigravity"] = f"dry-run {st}: {target}"
            else:
                report["antigravity"] = f"{st}: {target}"
                if st == "written":
                    _append_history({
                        "action": "apply",
                        "outcome": "applied",
                        "agent": "antigravity",
                        "server_name": clean_name,
                        "target": str(target.resolve()),
                        "existed_before": existed_before,
                        "backup_path": str(backup_path) if backup_path else None,
                        "post_hash": _file_sha256(target),
                        "post_entry_hash": _json_value_sha256(
                            read_json(target).get("mcpServers", {}).get(clean_name)
                        ),
                    })
        except Exception as exc:  # noqa: BLE001
            report["antigravity"] = f"{prefix}ERROR: {exc}"

    if "claude-code" in target_agents:
        claude = command_path("claude")
        if workspace is not None:
            target = workspace / ".mcp.json"
            existed_before = target.exists()
            try:
                st, backup_path = _merge_json_with_meta(
                    target, entry, server_name=clean_name, dry_run=dry_run,
                )
                if dry_run:
                    report["claude-code"] = f"dry-run project {st}: {target}"
                else:
                    report["claude-code"] = (
                        f"project {st}: {target}; approve the project MCP when Claude Code prompts"
                    )
                    if st == "written":
                        _append_history({
                            "action": "apply",
                            "outcome": "applied",
                            "agent": "claude-code",
                            "server_name": clean_name,
                            "target": str(target.resolve()),
                            "existed_before": existed_before,
                            "backup_path": str(backup_path) if backup_path else None,
                            "post_hash": _file_sha256(target),
                            "post_entry_hash": _json_value_sha256(
                                read_json(target).get("mcpServers", {}).get(clean_name)
                            ),
                        })
            except Exception as exc:  # noqa: BLE001
                report["claude-code"] = f"{prefix}ERROR: {exc}"
        elif claude:
            # Delegate user scope to official Claude CLI; never edit ~/.claude.json directly.
            state, state_msg = _cli_server_state(claude, clean_name)
            if state == "exists":
                report["claude-code"] = (
                    f"{prefix}skipped-existing: {clean_name} is already registered in Claude Code"
                )
            elif state == "unknown":
                report["claude-code"] = (
                    f"{prefix}not applied: could not safely determine whether the MCP "
                    f"server already exists; no changes made: {state_msg}"
                )
            elif dry_run:
                report["claude-code"] = (
                    f"dry-run would-apply via Claude CLI: "
                    f"{claude} mcp add --transport stdio --scope user {clean_name}"
                )
            else:
                cmd_args = [
                    claude, "mcp", "add", "--transport", "stdio", "--scope", "user",
                    clean_name, "--", entry["command"], *entry["args"],
                ]
                ok, msg = _run_cli(cmd_args)
                base_msg = "applied via Claude CLI" if ok else "CLI failed"
                report["claude-code"] = base_msg + (f": {msg}" if msg else "")
                if ok:
                    _append_history({
                        "action": "apply",
                        "outcome": "applied",
                        "agent": "claude-code",
                        "server_name": clean_name,
                        "target": "cli:claude:user",
                        "existed_before": False,
                        "backup_path": None,
                        "post_hash": None,
                    })
        else:
            report["claude-code"] = (
                f"{prefix}not applied: Claude CLI not found; use generated "
                "claude.project.mcp.json or install `claude` CLI"
            )

    if "codex" in target_agents:
        codex = command_path("codex")
        if codex:
            state, state_msg = _cli_server_state(codex, clean_name)
            if state == "exists":
                report["codex"] = (
                    f"{prefix}skipped-existing: {clean_name} is already registered in Codex"
                )
            elif state == "unknown":
                report["codex"] = (
                    f"{prefix}not applied: could not safely determine whether the MCP "
                    f"server already exists; no changes made: {state_msg}"
                )
            elif dry_run:
                report["codex"] = (
                    f"dry-run would-apply via Codex CLI: {codex} mcp add {clean_name}"
                )
            else:
                cmd_args = [
                    codex, "mcp", "add", clean_name, "--", entry["command"], *entry["args"],
                ]
                ok, msg = _run_cli(cmd_args)
                base_msg = "applied via Codex CLI" if ok else "CLI failed"
                report["codex"] = base_msg + (f": {msg}" if msg else "")
                if ok:
                    _append_history({
                        "action": "apply",
                        "outcome": "applied",
                        "agent": "codex",
                        "server_name": clean_name,
                        "target": "cli:codex",
                        "existed_before": False,
                        "backup_path": None,
                        "post_hash": None,
                    })
        else:
            report["codex"] = (
                f"{prefix}not applied: Codex CLI not found; "
                "use generated codex.config.toml fragment"
            )

    return report


def _rollback_json_target(
    agent: str,
    target: Path,
    clean_name: str,
    dry_run: bool,
) -> str:
    prefix = "dry-run " if dry_run else ""
    target_key = str(target.resolve())
    rec = _latest_managed_apply(agent, clean_name, target_key)
    if rec is None:
        return (
            f"{prefix}skipped-unmanaged: no UTO-managed apply record found for "
            f"{target}; no changes made"
        )
    if not target.exists():
        return f"{prefix}skipped-missing: target file does not exist: {target}"

    data = read_json(target)
    servers = data.get("mcpServers", {})
    if not isinstance(servers, dict):
        raise ValueError(f"mcpServers in {target} must be an object")  # noqa: TRY004

    cur_hash = _file_sha256(target)
    post_hash = rec.get("post_hash")
    existed_before = bool(rec.get("existed_before", True))
    backup_str = rec.get("backup_path")
    backup_file = Path(backup_str) if backup_str else None

    if (
        existed_before
        and backup_file is not None
        and backup_file.is_file()
        and post_hash
        and cur_hash == post_hash
    ):
        if dry_run:
            return f"dry-run would-restore-backup: {target} (from {backup_file})"
        _atomic_copy_restore(backup_file, target)
        _append_history({
            "action": "rollback",
            "outcome": "restored-backup",
            "agent": agent,
            "server_name": clean_name,
            "target": target_key,
            "backup_path": str(backup_file),
        })
        return f"restored-backup: {target} (from {backup_file})"

    if (not existed_before) and post_hash and cur_hash == post_hash:
        if dry_run:
            return f"dry-run would-remove-created-file: {target}"
        target.unlink()
        _append_history({
            "action": "rollback",
            "outcome": "removed-created-file",
            "agent": agent,
            "server_name": clean_name,
            "target": target_key,
            "backup_path": None,
        })
        return f"removed-created-file: {target}"

    if clean_name not in servers:
        return f"{prefix}skipped-missing: {clean_name} not present in {target}"

    # If the file changed after apply, remove UTO only when its own entry is
    # still exactly the value UTO wrote. Preserve a user-edited UTO entry.
    expected_entry_hash = rec.get("post_entry_hash")
    current_entry_hash = _json_value_sha256(servers[clean_name])
    if not expected_entry_hash or current_entry_hash != expected_entry_hash:
        return (
            f"{prefix}skipped-modified-entry: {clean_name} in {target} was changed "
            "after UTO applied it; no changes made"
        )

    if dry_run:
        return (
            f"dry-run would-remove-entry: {clean_name} from {target} "
            "(preserving newer user changes)"
        )

    del servers[clean_name]
    data["mcpServers"] = servers
    atomic_write(target, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    _append_history({
        "action": "rollback",
        "outcome": "removed-entry",
        "agent": agent,
        "server_name": clean_name,
        "target": target_key,
        "backup_path": None,
    })
    return f"removed-entry: {clean_name} from {target} (preserved newer user changes)"


def _rollback_cli_target(
    agent: str,
    cli_name: str,
    target_key: str,
    remove_args_prefix: list[str],
    display_cli: str,
    clean_name: str,
    dry_run: bool,
) -> str:
    prefix = "dry-run " if dry_run else ""
    if _latest_managed_apply(agent, clean_name, target_key) is None:
        return (
            f"{prefix}skipped-unmanaged: no UTO-managed CLI apply record found for "
            f"{display_cli}; no changes made"
        )
    cli = command_path(cli_name)
    if not cli:
        return f"{prefix}not rolled back: {display_cli} CLI not found"
    state, state_msg = _cli_server_state(cli, clean_name)
    if state == "missing":
        return f"{prefix}skipped-missing: {clean_name} is not configured in {display_cli}"
    if state == "unknown":
        return (
            f"{prefix}not rolled back: could not safely determine whether {clean_name} "
            f"exists in {display_cli}; no changes made: {state_msg}"
        )
    if dry_run:
        return f"dry-run would-remove via {display_cli} CLI: {cli} mcp remove {clean_name}"
    ok, msg = _run_cli([cli, *remove_args_prefix, clean_name])
    if ok:
        _append_history({
            "action": "rollback",
            "outcome": "removed-cli",
            "agent": agent,
            "server_name": clean_name,
            "target": target_key,
            "backup_path": None,
        })
        return f"rolled back via {display_cli} CLI" + (f": {msg}" if msg else "")
    return "CLI failed" + (f": {msg}" if msg else "")


def rollback_configs(
    workspace: Path | None = None,
    agents: set[str] | None = None,
    confirm: bool = False,
    dry_run: bool = False,
    server_name: str = SERVER_NAME,
) -> dict[str, str]:
    """Safely roll back only UTO-managed MCP registrations without harming user servers."""
    if not confirm and not dry_run:
        raise ValueError(
            "rollback changes nothing without --confirm (or use --dry-run to preview)."
        )
    clean_name = _validate_server_name(server_name)
    if workspace is not None and not workspace.is_dir():
        raise ValueError(f"--workspace must be an existing directory: {workspace}")

    target_agents = set(agents) if agents else set(SUPPORTED_AGENTS)
    unknown = target_agents - set(SUPPORTED_AGENTS)
    if unknown:
        raise ValueError(f"Unsupported agent(s): {', '.join(sorted(unknown))}")

    report: dict[str, str] = {}
    h = home()
    prefix = "dry-run " if dry_run else ""

    if "antigravity" in target_agents:
        target = h / ".gemini/config/mcp_config.json"
        try:
            report["antigravity"] = _rollback_json_target(
                "antigravity", target, clean_name, dry_run,
            )
        except Exception as exc:  # noqa: BLE001
            report["antigravity"] = f"{prefix}ERROR: {exc}"

    if "claude-code" in target_agents:
        if workspace is not None:
            target = workspace / ".mcp.json"
            try:
                report["claude-code"] = _rollback_json_target(
                    "claude-code", target, clean_name, dry_run,
                )
            except Exception as exc:  # noqa: BLE001
                report["claude-code"] = f"{prefix}ERROR: {exc}"
        else:
            report["claude-code"] = _rollback_cli_target(
                "claude-code",
                "claude",
                "cli:claude:user",
                ["mcp", "remove", "--scope", "user"],
                "Claude",
                clean_name,
                dry_run,
            )

    if "codex" in target_agents:
        report["codex"] = _rollback_cli_target(
            "codex",
            "codex",
            "cli:codex",
            ["mcp", "remove"],
            "Codex",
            clean_name,
            dry_run,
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
        "history_log": str(history_log_path()),
        "workspace_env": ws_env or "(not set)",
        "governance_note": (
            "Project governance packs are indexed via .agent/AGENTS.md (or AGENTS.md) -> "
            ".ctxscribe/governance/AGENTS.md."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Standalone CLI entrypoint for uto-adapter / scripts/uto-adapter.ps1."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        prog="uto-adapter",
        description="Detect agents and generate/apply/rollback UTO MCP configuration safely",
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
    app.add_argument("--dry-run", action="store_true", help="Preview apply without making changes")
    app.add_argument("--uvx", action="store_true", help="Use uvx --from ... arr-mcp entry")
    app.add_argument("--server-name", default=SERVER_NAME, help="MCP server key name")

    rb = sub.add_parser(
        "rollback",
        help="Safely remove only UTO-managed MCP registrations recorded in history",
    )
    rb.add_argument("--workspace", type=Path, default=None, help="Claude Code .mcp.json root")
    rb.add_argument(
        "--agent",
        choices=list(SUPPORTED_AGENTS),
        action="append",
        help="Target agent(s) (repeatable)",
    )
    rb.add_argument("--confirm", action="store_true", help="Required to apply rollback")
    rb.add_argument("--dry-run", action="store_true", help="Preview rollback without changes")
    rb.add_argument("--server-name", default=SERVER_NAME, help="MCP server key name")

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
        if not args.confirm and not args.dry_run:
            parser.error(
                "apply changes nothing without --confirm (or use --dry-run to preview)."
            )
        if args.workspace is not None and not args.workspace.is_dir():
            parser.error("--workspace must be an existing directory")
        payload = apply_configs(
            root=root,
            workspace=args.workspace,
            agents=set(args.agent) if args.agent else None,
            confirm=args.confirm,
            dry_run=args.dry_run,
            use_uvx=args.uvx,
            server_name=args.server_name,
        )
    elif args.command == "rollback":
        if not args.confirm and not args.dry_run:
            parser.error(
                "rollback changes nothing without --confirm (or use --dry-run to preview)."
            )
        if args.workspace is not None and not args.workspace.is_dir():
            parser.error("--workspace must be an existing directory")
        payload = rollback_configs(
            workspace=args.workspace,
            agents=set(args.agent) if args.agent else None,
            confirm=args.confirm,
            dry_run=args.dry_run,
            server_name=args.server_name,
        )
    else:
        payload = adapter_status(root=root, use_uvx=args.uvx)

    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
