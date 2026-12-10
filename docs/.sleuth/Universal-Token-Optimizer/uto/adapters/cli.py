from __future__ import annotations
import argparse, json, os
from pathlib import Path
from .core import detect_agents, build_artifacts, apply_configs, status


def main():
    parser = argparse.ArgumentParser(prog="uto-adapter", description="Detect agents and generate/apply UTO MCP configuration safely")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("detect", help="Detect Antigravity, Claude Code, and Codex")
    gen = sub.add_parser("generate", help="Generate separate config snippets without editing IDE files")
    gen.add_argument("--output", type=Path, default=Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) / "UTO/generated-configs")
    gen.add_argument("--workspace", type=Path)
    app = sub.add_parser("apply", help="Merge into supported IDE config without overwriting existing servers")
    app.add_argument("--workspace", type=Path, help="For Claude Code, use project .mcp.json scope")
    app.add_argument("--agent", choices=["antigravity", "claude-code", "codex"], action="append")
    app.add_argument("--confirm", action="store_true", help="Required to write config changes")
    st = sub.add_parser("status", help="Show detected agents and UTO runtime")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if args.command == "detect":
        print(json.dumps([a.__dict__ for a in detect_agents()], indent=2, ensure_ascii=False))
    elif args.command == "generate":
        print(json.dumps(build_artifacts(root, args.output, args.workspace), indent=2, ensure_ascii=False))
    elif args.command == "apply":
        if not args.confirm:
            parser.error("apply changes nothing without --confirm. Review with `uto-adapter generate` first.")
        if args.workspace and not args.workspace.is_dir():
            parser.error("--workspace must be an existing directory")
        print(json.dumps(apply_configs(root, args.workspace, set(args.agent) if args.agent else None), indent=2, ensure_ascii=False))
    elif args.command == "status":
        print(json.dumps(status(root), indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
