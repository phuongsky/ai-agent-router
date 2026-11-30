from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, NoReturn

from . import __version__, core


class _ProjectUnresolvedError(core.RouterError):
    """Raised when --project is omitted and CWD is not inside any registered project."""


_ERROR_CODES: tuple[tuple[type[BaseException], str], ...] = (
    (_ProjectUnresolvedError, "PROJECT_UNRESOLVED"),
    (core.ProjectNotFound, "PROJECT_NOT_FOUND"),
    (core.UnsafePath, "UNSAFE_PATH"),
    (core.InvalidConfiguration, "INVALID_CONFIGURATION"),
    (core.RouterError, "ROUTER_ERROR"),
)


def cli_envelope(
    success: bool,
    data: Any = None,
    code: str | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    """Build the uniform JSON response envelope."""
    return {
        "success": success,
        "data": data if success else None,
        "error": None if success else {"code": code or "ROUTER_ERROR", "message": message or "Unknown error"},
    }


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


class JsonArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that emits JSON error envelopes to stdout on parse failures."""

    def error(self, message: str) -> NoReturn:
        _emit(cli_envelope(False, code="INVALID_ARGUMENT", message=message))
        self.exit(1)


def parse_list_arg(val: Any, allow_comma: bool = False) -> list[str]:
    """Normalize CLI list arguments from lists, JSON arrays, or delimited strings."""
    if val is None:
        return []
    if isinstance(val, (list, tuple)):
        items: list[str] = []
        for entry in val:
            items.extend(parse_list_arg(entry, allow_comma=allow_comma))
        return items

    text = str(val).strip()
    if not text:
        return []

    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            return [item for entry in parsed for item in parse_list_arg(entry, allow_comma=False)]

    if ";" in text:
        parts = text.split(";")
    elif allow_comma and "," in text:
        parts = text.split(",")
    else:
        parts = [text]
    return [part.strip() for part in parts if part.strip()]


def _add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Output JSON envelope (always enabled)",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser with all subcommands."""
    parser = JsonArgumentParser(prog="arr", description="AI Requirement Router")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--json", action="store_true", help="Output JSON envelope (always enabled)")
    sub = parser.add_subparsers(dest="command", required=True, parser_class=JsonArgumentParser)

    reg = sub.add_parser("register", help="Register a local project")
    reg.add_argument("path_pos", metavar="path", nargs="?", default=None, help="Project directory (default: .)")
    reg.add_argument("--path", dest="path_opt", default=None, help="Project directory path")
    reg.add_argument("--id", default="", help="Optional project ID")
    reg.add_argument("--name", default="", help="Optional project display name")
    reg.add_argument("--no-scan", action="store_true", help="Skip automatic codebase scanning and module discovery")
    _add_json_flag(reg)

    list_proj = sub.add_parser("list-projects", aliases=["list"], help="List registered projects")
    _add_json_flag(list_proj)

    list_mod = sub.add_parser("list-modules", aliases=["modules"], help="List modules in a project")
    list_mod.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(list_mod)

    classify_p = sub.add_parser("classify", help="Classify a software requirement")
    classify_p.add_argument("--request", "--text", dest="request", required=True, help="Requirement request text")
    classify_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    classify_p.add_argument("--module", default="", help="Semantic module hint")
    classify_p.add_argument("--type", default="feature", help="Requirement type")
    _add_json_flag(classify_p)

    save_p = sub.add_parser("save", help="Save a requirement into its module Markdown file")
    save_p.add_argument("--module", required=True, help="Target module ID")
    save_p.add_argument("--title", required=True, help="Requirement title")
    save_p.add_argument("--request", default="", help="Original request text (defaults to title)")
    save_p.add_argument("--description", default="", help="Detailed requirement description")
    save_p.add_argument("--type", default="feature", help="Requirement type")
    save_p.add_argument("--criteria", action="append", default=None, help="Acceptance criterion (repeatable)")
    save_p.add_argument("--related", action="append", default=None, help="Related module IDs (repeatable)")
    save_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(save_p)

    search_p = sub.add_parser("search", help="Search saved requirements")
    search_p.add_argument("--query", required=True, help="Search query")
    search_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    search_p.add_argument("--limit", type=int, default=20, help="Maximum number of results")
    _add_json_flag(search_p)

    scan_p = sub.add_parser("scan", help="Read-only summary of the workspace structure")
    scan_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    scan_p.add_argument("--max-depth", type=int, default=3, help="Directory depth to report (default: 3)")
    scan_p.add_argument("--max-entries", type=int, default=500, help="Cap on reported paths (default: 500)")
    _add_json_flag(scan_p)

    add_mod_p = sub.add_parser("add-modules", help="Register new modules in .requirement-router/modules.json")
    add_mod_p.add_argument(
        "--modules-file",
        nargs="?",
        default="new_modules.json",
        help="Path to JSON file with module definitions (default: .requirement-router/new_modules.json, or '-' for stdin)",
    )
    add_mod_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    add_mod_p.add_argument("--dry-run", action="store_true", help="Validate and report, write nothing")
    _add_json_flag(add_mod_p)

    sync_p = sub.add_parser("sync", help="Synchronize requirements Git status and agent context")
    sync_sub = sync_p.add_subparsers(dest="sync_command", required=True, parser_class=JsonArgumentParser)

    sync_status_p = sync_sub.add_parser("status", help="Inspect Git status and duplicate requirement IDs")
    sync_status_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(sync_status_p)

    sync_ctx_p = sync_sub.add_parser("context", help="Inject or update managed context block in AGENTS.md")
    sync_ctx_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    sync_ctx_p.add_argument("--targets", default="AGENTS.md", help="Comma-separated target context files (default: AGENTS.md)")
    sync_ctx_p.add_argument("--inline", action="store_true", help="Inline full index into secondary targets instead of @AGENTS.md")
    sync_ctx_p.add_argument("--dry-run", action="store_true", help="Validate and report without writing to disk")
    _add_json_flag(sync_ctx_p)

    export_p = sub.add_parser("export", help="Export requirements to consolidated markdown bundle")
    export_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    export_p.add_argument("--bundle", action="store_true", default=True, help="Export as single bundled markdown file (default: true)")
    export_p.add_argument("--output", default=None, help="Output markdown bundle path")
    export_p.add_argument("--dry-run", action="store_true", help="Preview export without writing to disk")
    _add_json_flag(export_p)

    plan_p = sub.add_parser("plan", help="Generate or update module requirement analysis & implementation plan")
    plan_p.add_argument("--module", "-m", default=None, help="Target module ID")
    plan_p.add_argument("--all", action="store_true", help="Generate or update plans for all registered modules")
    plan_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(plan_p)

    gov_p = sub.add_parser("governance", help="Manage Business Rule Governance (BRG) structure and rules")
    gov_sub = gov_p.add_subparsers(dest="gov_command", required=True, parser_class=JsonArgumentParser)

    gov_init_p = gov_sub.add_parser("init", help="Scaffold Business Rule Governance structure in .requirement-router/governance")
    gov_init_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    gov_init_p.add_argument("--force", action="store_true", help="Force overwrite of existing governance files")
    _add_json_flag(gov_init_p)

    gov_status_p = gov_sub.add_parser("status", help="Inspect Business Rule Governance status and active rules")
    gov_status_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(gov_status_p)

    index_p = sub.add_parser("index", help="Generate or update requirements Master Index (_index.md) and Routing Rules (_routing-rules.md)")
    index_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(index_p)

    return parser


def _resolve_project(project_id: str | None) -> dict[str, Any]:
    if project_id is not None:
        clean_id = project_id.strip()
        if not clean_id:
            raise _ProjectUnresolvedError("Project ID cannot be empty.")
        return core.get_project(clean_id)
    found = core.find_project_by_path()
    if found is None:
        raise _ProjectUnresolvedError(
            "No registered project found for current working directory. "
            "Run 'arr register .' or pass --project <id>."
        )
    root = Path(found["root"]).expanduser().resolve()
    if not root.is_dir():
        raise core.ProjectNotFound(f"Registered project folder is missing: {root}")
    return found


def _handle_register(args: argparse.Namespace) -> dict[str, Any]:
    target = args.path_opt if args.path_opt is not None else (args.path_pos if args.path_pos is not None else ".")
    resolved_target = os.path.abspath(os.path.expanduser(target))
    no_scan = getattr(args, "no_scan", False)
    return core.auto_register_project(
        path=resolved_target,
        project_id=args.id,
        name=args.name,
        auto_scan=not no_scan,
    )


def _handle_list_projects(_args: argparse.Namespace) -> dict[str, Any]:
    items = []
    for project in core.get_projects():
        root = Path(project["root"]).expanduser()
        items.append({
            "id": project["id"],
            "name": project.get("name", project["id"]),
            "root": str(root),
            "enabled": project.get("enabled", True),
            "exists": root.is_dir(),
        })
    return {"registry": str(core.REGISTRY_PATH), "projects": items}


def _handle_list_modules(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return {"project_id": project["id"], "modules": core.get_modules(project)}


def _handle_classify(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.classify(project["id"], args.request, args.module, args.type)


def _handle_save(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    request_text = args.request.strip() or args.title
    criteria = parse_list_arg(args.criteria, allow_comma=False) or None
    related = parse_list_arg(args.related, allow_comma=True) or None
    return core.save_requirement(
        project_id=project["id"],
        request_text=request_text,
        ai_module=args.module,
        title=args.title,
        description=args.description,
        ai_type=args.type,
        acceptance_criteria=criteria,
        related_modules=related,
    )


def _handle_search(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.search_requirements(project["id"], args.query, limit=args.limit)


def _handle_scan(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.scan_project(project["id"], max_depth=args.max_depth, max_entries=args.max_entries)


def _handle_add_modules(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    root = Path(project["root"]).resolve()
    config_dir = root / core.CONFIG_NAME

    modules_file_arg = getattr(args, "modules_file", None)
    if modules_file_arg == "-":
        raw = sys.stdin.read()
    else:
        target_name = modules_file_arg if modules_file_arg else "new_modules.json"
        target_path = Path(target_name)

        if target_path.is_absolute():
            mf_path = target_path
        else:
            candidate_config = (
                config_dir / target_path.name
                if target_path.parent == Path(".")
                else config_dir / target_path
            )
            candidate_cwd = (Path.cwd() / target_path).resolve()
            candidate_root = (root / target_path).resolve()

            if candidate_config.is_file():
                mf_path = candidate_config
            elif candidate_cwd.is_file():
                mf_path = candidate_cwd
            elif candidate_root.is_file():
                mf_path = candidate_root
            else:
                mf_path = config_dir / target_path.name

        if not mf_path.is_file():
            raise core.RouterError(f"Modules file does not exist: {mf_path}")
        raw = mf_path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise core.RouterError(f"Invalid JSON in modules file: {exc}") from exc

    if isinstance(data, dict):
        modules = data.get("modules")
        if not isinstance(modules, list):
            raise core.RouterError("JSON object must contain a 'modules' array.")
    elif isinstance(data, list):
        modules = data
    else:
        raise core.RouterError("Modules file must contain a JSON object with 'modules' or a JSON array.")

    return core.add_modules(project["id"], modules, dry_run=args.dry_run)


def _handle_sync_status(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.get_sync_status(project["id"])


def _handle_sync_context(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    raw_targets = getattr(args, "targets", "AGENTS.md")
    targets = parse_list_arg(raw_targets, allow_comma=True)
    return core.sync_context(
        project["id"],
        targets=targets,
        inline=getattr(args, "inline", False),
        dry_run=getattr(args, "dry_run", False),
    )


def _handle_sync(args: argparse.Namespace) -> dict[str, Any]:
    cmd = getattr(args, "sync_command", None)
    if cmd == "status":
        return _handle_sync_status(args)
    if cmd == "context":
        return _handle_sync_context(args)
    raise core.RouterError(f"Unknown sync subcommand: {cmd}")


def _handle_export(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.export_requirements(
        project["id"],
        bundle=getattr(args, "bundle", True),
        output_path=getattr(args, "output", None),
        dry_run=getattr(args, "dry_run", False),
    )


def _handle_plan(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    if getattr(args, "all", False):
        return core.generate_all_analysis_plans(project["id"])
    if getattr(args, "module", None):
        return core.generate_or_update_analysis_plan(project["id"], args.module)
    raise core.RouterError("Must specify either --module <module_id> or --all.")


def _handle_governance(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    if args.gov_command == "init":
        return core.init_governance(project["id"], force=getattr(args, "force", False))
    if args.gov_command == "status":
        return core.get_governance_status(project["id"])
    raise core.RouterError(f"Unknown governance subcommand: {args.gov_command}")


def _handle_index(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.ensure_requirements_meta_files(project["id"], create_if_missing=True)


_HANDLERS = {
    "register": _handle_register,
    "list-projects": _handle_list_projects,
    "list": _handle_list_projects,
    "list-modules": _handle_list_modules,
    "modules": _handle_list_modules,
    "classify": _handle_classify,
    "save": _handle_save,
    "search": _handle_search,
    "scan": _handle_scan,
    "add-modules": _handle_add_modules,
    "sync": _handle_sync,
    "export": _handle_export,
    "plan": _handle_plan,
    "governance": _handle_governance,
    "index": _handle_index,
}


def _error_code_for(exc: core.RouterError) -> str:
    for exc_type, code in _ERROR_CODES:
        if isinstance(exc, exc_type):
            return code
    return "ROUTER_ERROR"


def main(args: list[str] | None = None) -> int:
    """CLI entrypoint returning exit code 0 on success or 1 on error."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = build_parser()
    try:
        parsed = parser.parse_args(args)
    except SystemExit as exc:
        if exc.code == 0:
            return 0
        return exc.code if isinstance(exc.code, int) else 1

    try:
        handler = _HANDLERS[parsed.command]
        result = handler(parsed)
    except core.RouterError as exc:
        _emit(cli_envelope(False, code=_error_code_for(exc), message=str(exc)))
        return 1
    except Exception as exc:
        _emit(cli_envelope(False, code="ROUTER_ERROR", message=f"Unexpected error: {exc}"))
        return 1

    _emit(cli_envelope(True, data=result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
