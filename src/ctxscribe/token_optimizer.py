"""Universal Token Optimizer (UTO) core engine — local-first, standard-library only."""

from __future__ import annotations

import fnmatch
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

from ._paths import data_root
from .secret_filter import SECRET_GLOBS as _SECRET_GLOBS
from .secret_filter import SECRET_NAMES as _SECRET_NAMES
from .secret_filter import is_secret_name, redact_text

TEXT_EXTS: set[str] = {
    ".cs", ".cshtml", ".razor", ".csproj", ".sln", ".json", ".xml", ".config",
    ".md", ".txt", ".py", ".ps1", ".sql", ".js", ".ts", ".tsx", ".jsx",
    ".yml", ".yaml", ".toml", ".ini", ".sh", ".bat", ".cmd", ".resx",
    ".gitignore", ".css", ".scss", ".html", ".go", ".rs", ".java", ".kt",
    ".rb", ".php",
}

SKIP_DIRS: set[str] = {
    ".git", ".vs", "bin", "obj", "node_modules", ".venv", "venv", "packages",
    "dist", "build", "__pycache__", ".next", ".pytest_cache", ".ruff_cache",
    ".mypy_cache",
}

SECRET_NAMES = _SECRET_NAMES
SECRET_GLOBS = _SECRET_GLOBS

DEFAULT_TOKEN_BUDGET: dict[str, int] = {
    "max_file_tokens_warning": 4000,
    "max_file_tokens_critical": 12000,
    "max_search_snippet_chars": 1800,
    "max_estimate_file_bytes": 2_000_000,
    "max_search_file_bytes": 1_000_000,
}

CRITICAL_RE = re.compile(
    r"(?i)(\b(error|exception|fatal|failed|failure|traceback|assert|assertionerror|"
    r"warning|warn|denied|timeout|timed out|deadlock|stack trace|build failed|"
    r"test failed|sqlexception|sqlstate|syntax error|foreign key|primary key|"
    r"constraint)\b|\b(ORA-\d+|Msg\s+\d+,\s*Level\s+\d+)\b|"
    r"\b\d+\s+(failed|errors?)\b|\bFAIL\b|\[ERR\]|^\s*(Expected|Actual):)"
)

STACK_RE = re.compile(
    r'(?i)(^\s*at\s+.+\(.+\)|^\s*---\s*End of stack trace|^Traceback|'
    r'^\s*File ".+", line \d+|^\s*Caused by:|^\s*Inner Exception)'
)

PROGRESS_RE = re.compile(
    r"(?i)(^\s*(restore|determining projects|checking|downloading|progress|"
    r"compiling|building)\.\.\.|^\s*\d{1,3}%\s|^\s*\[\s*\d+%\s*\])"
)

_PROTECTED_INSTRUCTION_FILES = {"agents.md", "claude.md", "gemini.md"}
_PROTECTED_RULE_FILES = {
    "rule.yaml", "rule.md", "governance.md", "rule-index.md",
    "rule-change-policy.md", "rule-priority.md",
}
_PROTECTED_REQ_META_FILES = {"_index.md", "_routing-rules.md"}


def estimate_tokens(text: str) -> int:
    """Estimate token count using chars/4 heuristic (0 for empty string)."""
    if not text:
        return 0
    return math.ceil(len(text) / 4)


def data_home() -> Path:
    """Return local UTO data directory (respects UTO_DATA_DIR override)."""
    override = os.environ.get("UTO_DATA_DIR", "").strip()
    if override:
        p = Path(override).expanduser().resolve()
    else:
        p = (data_root() / "UTO" / "data").expanduser().resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p


def memory_dir() -> Path:
    """Return local UTO JSONL memory directory."""
    p = data_home() / "memory"
    p.mkdir(parents=True, exist_ok=True)
    return p


def stats_db() -> Path:
    """Ensure local SQLite analytics database exists and return its path."""
    p = data_home() / "uto_stats.sqlite3"
    conn = sqlite3.connect(p)
    try:
        with conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS events("
                "id INTEGER PRIMARY KEY, ts REAL, tool TEXT, project TEXT, "
                "input_chars INTEGER, output_chars INTEGER, "
                "input_tokens INTEGER, output_tokens INTEGER, "
                "saved_tokens INTEGER, details TEXT)"
            )
    finally:
        conn.close()
    return p


def record_stat(
    tool: str,
    project: str,
    original: str,
    optimized: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a token optimization / tool call event in local SQLite stats DB."""
    db = stats_db()
    it = estimate_tokens(original)
    ot = estimate_tokens(optimized)
    saved = max(0, it - ot)
    conn = sqlite3.connect(db)
    try:
        with conn:
            conn.execute(
                "INSERT INTO events(ts,tool,project,input_chars,output_chars,"
                "input_tokens,output_tokens,saved_tokens,details) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    time.time(),
                    tool,
                    project,
                    len(original),
                    len(optimized),
                    it,
                    ot,
                    saved,
                    json.dumps(details or {}, ensure_ascii=False),
                ),
            )
    finally:
        conn.close()
    return {
        "input_tokens_estimate": it,
        "output_tokens_estimate": ot,
        "saved_tokens_estimate": saved,
        "reduction_percent": round((1 - len(optimized) / max(1, len(original))) * 100, 2),
    }


def safe_workspace(root: str) -> Path:
    """Resolve and verify workspace directory against existence and UTO_WORKSPACES allow-list."""
    p = Path(root).expanduser().resolve()
    if not p.exists() or not p.is_dir():
        raise ValueError(f"Workspace does not exist or is not a directory: {p}")
    allowed = os.environ.get("UTO_WORKSPACES", "").strip()
    if allowed:
        roots = [
            Path(x.strip()).expanduser().resolve()
            for x in allowed.split(os.pathsep)
            if x.strip()
        ]
        if not any(p == r or r in p.parents for r in roots):
            raise PermissionError(f"Workspace is outside UTO_WORKSPACES allow-list: {p}")
        return p
    # Secure default: only the current working directory tree or a registered project.
    roots = [Path.cwd().resolve(), *_registered_project_roots()]
    if not any(p == r or r in p.parents for r in roots):
        raise PermissionError(
            f"Workspace is outside the current directory and registered projects: {p}. "
            "Set UTO_WORKSPACES to allow additional roots."
        )
    return p


def _registered_project_roots() -> list[Path]:
    try:
        from . import core
        return [Path(proj["root"]).resolve() for proj in core.load_registry()["projects"]
                if proj.get("root")]
    except Exception:  # registry unreadable: fall back to cwd only
        return []


def is_secret_file(p: Path) -> bool:
    """Return True if path looks like a secret, key, or credential file."""
    return is_secret_name(p.name)


def is_skipped(p: Path) -> bool:
    """Return True if path belongs to skipped build/VCS dirs, is secret, or is a symlink."""
    relparts = {part.lower() for part in p.parts}
    return bool(relparts & SKIP_DIRS) or is_secret_file(p) or p.is_symlink()


def classify_protected_file(rel_posix: str) -> str | None:
    """Return protection category if relative POSIX path is a protected business/agent file."""
    norm = rel_posix.replace("\\", "/").lower()
    filename = Path(norm).name
    if filename in _PROTECTED_INSTRUCTION_FILES:
        return "agent-instructions"
    if filename.endswith(".resx"):
        return "localization"
    if (
        "/business-rules/" in f"/{norm}"
        or filename in _PROTECTED_RULE_FILES
        or "rulebook" in norm
    ):
        return "business-rules"
    if (
        norm.endswith("-requirement.md")
        or norm.endswith("-requirement-analysis-plan.md")
        or filename in _PROTECTED_REQ_META_FILES
        or norm.endswith(".ctxscribe/modules.json")
        or norm.endswith(".ctxscribe/config.json")
        or norm.endswith(".requirement-router/modules.json")
    ):
        return "requirements"
    return None


def is_critical_line(line: str) -> bool:
    """Return True if line contains error, warning, SQL error, assertion, or stack trace evidence."""
    return bool(CRITICAL_RE.search(line) or STACK_RE.search(line))


def estimate_input(text: str = "", file_path: str = "") -> dict[str, Any]:
    """Estimate token count from either supplied text or a local text file."""
    if bool(text) == bool(file_path):
        raise ValueError("Provide exactly one of text or file_path.")
    if file_path:
        p = Path(file_path).expanduser().resolve()
        if os.environ.get("UTO_WORKSPACES", "").strip():
            safe_workspace(str(p.parent))
        if not p.is_file():
            raise ValueError(f"file_path must point to an existing file: {p}")
        if is_secret_file(p):
            raise PermissionError(f"Refusing to read likely secret file: {p.name}")
        if p.stat().st_size > DEFAULT_TOKEN_BUDGET["max_estimate_file_bytes"]:
            raise ValueError("File exceeds 2 MB safety limit.")
        content = p.read_text(encoding="utf-8", errors="replace")
        return {
            "characters": len(content),
            "estimated_tokens": estimate_tokens(content),
            "method": "ceil(characters/4)",
            "exact": False,
            "file_path": str(p),
            "protected_category": classify_protected_file(p.as_posix()),
        }
    return {
        "characters": len(text),
        "estimated_tokens": estimate_tokens(text),
        "method": "ceil(characters/4)",
        "exact": False,
    }


def optimize_output(text: str, project: str = "") -> tuple[str, dict[str, Any]]:
    """Safely reduce repetitive terminal/log output while preserving all critical evidence."""
    if not text:
        return "", {
            "reason": "empty input",
            "preserved_critical_lines": 0,
            "removed_lines": 0,
        }

    lines = text.splitlines()
    seen: set[str] = set()
    out: list[str] = []
    removed = 0
    critical_count = 0

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if out and out[-1] != "":
                out.append("")
            else:
                removed += 1
            continue
        if is_critical_line(line):
            out.append(line)
            critical_count += 1
            continue
        if PROGRESS_RE.search(line):
            removed += 1
            continue
        if stripped in seen:
            removed += 1
            continue
        seen.add(stripped)
        out.append(line)

    while out and not out[-1].strip():
        out.pop()
    optimized = "\n".join(out)

    original_critical = [x for x in lines if is_critical_line(x)]
    retained_critical = [x for x in optimized.splitlines() if is_critical_line(x)]
    if retained_critical != original_critical:
        return text, {
            "reason": "fail-safe: critical line preservation check failed; returned original",
            "preserved_critical_lines": len(original_critical),
            "removed_lines": 0,
        }

    metrics = record_stat(
        "optimize_output",
        project,
        text,
        optimized,
        {"removed_lines": removed, "critical_lines": critical_count},
    )
    return optimized, {
        "reason": "safe line filtering and duplicate collapse",
        "preserved_critical_lines": critical_count,
        "removed_lines": removed,
        **metrics,
    }


def search_context(
    workspace: str,
    query: str,
    max_results: int = 8,
    max_chars: int = 1800,
    include_globs: list[str] | None = None,
) -> dict[str, Any]:
    """Read-only lexical search over text source files inside workspace."""
    root = safe_workspace(workspace)
    terms = [t.lower() for t in re.findall(r"[\w.-]{2,}", query) if t.strip()]
    if not terms:
        raise ValueError("Query must contain at least one searchable term.")

    clamped_results = max(1, min(int(max_results), 30))
    clamped_chars = max(100, min(int(max_chars), 10000))
    results: list[dict[str, Any]] = []
    scanned = 0

    for p in root.rglob("*"):
        if not p.is_file() or is_skipped(p) or p.suffix.lower() not in TEXT_EXTS:
            continue
        rel = p.relative_to(root).as_posix()
        if include_globs and not any(fnmatch.fnmatch(rel, g) for g in include_globs):
            continue
        try:
            if p.stat().st_size > DEFAULT_TOKEN_BUDGET["max_search_file_bytes"]:
                continue
            content = p.read_text(encoding="utf-8", errors="ignore")
            if "\x00" in content[:2000]:
                continue
        except OSError:
            continue
        scanned += 1
        lines = content.splitlines()
        for i, line in enumerate(lines):
            low = line.lower()
            score = sum(low.count(t) for t in terms)
            if score:
                start = max(0, i - 3)
                end = min(len(lines), i + 4)
                snippet, redactions = redact_text(
                    "\n".join(f"{j + 1}: {lines[j]}" for j in range(start, end)))
                results.append({
                    "path": rel,
                    "line": i + 1,
                    "score": score,
                    "snippet": snippet[:clamped_chars],
                    **({"redacted": redactions} if redactions else {}),
                })

    results.sort(key=lambda x: (-x["score"], x["path"], x["line"]))
    selected = results[:clamped_results]
    record_stat(
        "search_context",
        str(root),
        query,
        query,
        {"files_scanned": scanned, "matches": len(results), "savings_not_applicable": True},
    )
    return {
        "workspace": str(root),
        "query": query,
        "files_scanned": scanned,
        "matches_found": len(results),
        "results": selected,
        "note": "Read-only lexical search; snippets are references, not a complete semantic analysis.",
    }


def get_memory(
    project: str,
    scope: str = "project",
    query: str = "",
    limit: int = 10,
) -> dict[str, Any]:
    """Read-only retrieval of local project/session JSONL memory entries."""
    if scope not in ("project", "session", "all"):
        raise ValueError("scope must be 'project', 'session', or 'all'.")
    base = memory_dir()
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", project).strip("._") or "default"
    candidates = [base / f"{safe}.jsonl"]
    if scope == "session":
        candidates += sorted(base.glob(f"{safe}.session.*.jsonl"), reverse=True)
    elif scope == "all":
        candidates = sorted(base.glob(f"{safe}*.jsonl"))

    rows: list[dict[str, Any]] = []
    q = query.lower().strip()
    for f in candidates:
        if not f.is_file():
            continue
        try:
            for raw in f.read_text(encoding="utf-8").splitlines():
                if not raw.strip():
                    continue
                item = json.loads(raw)
                if not isinstance(item, dict):
                    continue
                hay = " ".join(
                    str(item.get(k, "")) for k in ("content", "tags", "title")
                ).lower()
                if not q or q in hay or any(t in hay for t in q.split()):
                    rows.append(item)
        except (OSError, json.JSONDecodeError):
            continue

    rows.sort(key=lambda x: str(x.get("updated_at", "")), reverse=True)
    clamped_limit = max(1, min(int(limit), 50))
    selected = rows[:clamped_limit]
    return {
        "project": project,
        "scope": scope,
        "count": len(selected),
        "items": selected,
        "memory_directory": str(base),
        "note": "Read-only retrieval. Add/edit memory JSONL manually; secrets must never be stored.",
    }


def get_stats(days: int = 30, project: str = "") -> dict[str, Any]:
    """Retrieve local SQLite token usage and savings estimates for the given period."""
    db = stats_db()
    clamped_days = max(1, min(int(days), 3650))
    since = time.time() - clamped_days * 86400
    args: list[Any] = [since]
    where = "WHERE ts>=?"
    if project:
        where += " AND project=?"
        args.append(project)

    conn = sqlite3.connect(db)
    try:
        conn.row_factory = sqlite3.Row
        sql = (
            "SELECT tool, COUNT(*) calls, SUM(input_tokens) input_tokens, "
            "SUM(output_tokens) output_tokens, SUM(saved_tokens) saved_tokens, "
            "SUM(input_chars) input_chars, SUM(output_chars) output_chars "
            f"FROM events {where} GROUP BY tool ORDER BY saved_tokens DESC"
        )
        rows = [dict(r) for r in conn.execute(sql, args)]
        totals_sql = (
            "SELECT COUNT(*), COALESCE(SUM(input_tokens),0), "
            "COALESCE(SUM(output_tokens),0), COALESCE(SUM(saved_tokens),0) "
            f"FROM events {where}"
        )
        totals = conn.execute(totals_sql, args).fetchone()
    finally:
        conn.close()

    return {
        "period_days": clamped_days,
        "project_filter": project or None,
        "calls": totals[0] if totals else 0,
        "input_tokens_estimate": totals[1] if totals else 0,
        "output_tokens_estimate": totals[2] if totals else 0,
        "saved_tokens_estimate": totals[3] if totals else 0,
        "by_tool": rows,
        "database": str(db),
        "note": "Estimates based on chars/4; these are not provider billing records.",
    }


def inventory_workspace(
    workspace: str,
    top: int = 30,
    include_globs: list[str] | None = None,
) -> dict[str, Any]:
    """Scan workspace text files and rank the largest token consumers with budget status."""
    root = safe_workspace(workspace)
    clamped_top = max(1, min(int(top), 200))
    warn_thresh = DEFAULT_TOKEN_BUDGET["max_file_tokens_warning"]
    crit_thresh = DEFAULT_TOKEN_BUDGET["max_file_tokens_critical"]

    entries: list[dict[str, Any]] = []
    total_tokens = 0
    protected_count = 0
    warn_count = 0
    crit_count = 0

    for p in root.rglob("*"):
        if not p.is_file() or is_skipped(p) or p.suffix.lower() not in TEXT_EXTS:
            continue
        rel = p.relative_to(root).as_posix()
        if include_globs and not any(fnmatch.fnmatch(rel, g) for g in include_globs):
            continue
        try:
            if p.stat().st_size > DEFAULT_TOKEN_BUDGET["max_estimate_file_bytes"]:
                continue
            content = p.read_text(encoding="utf-8", errors="ignore")
            if "\x00" in content[:2000]:
                continue
        except OSError:
            continue

        tok = estimate_tokens(content)
        total_tokens += tok
        protected_cat = classify_protected_file(rel)
        if protected_cat:
            protected_count += 1
        if tok >= crit_thresh:
            budget_status = "critical"
            crit_count += 1
        elif tok >= warn_thresh:
            budget_status = "warning"
            warn_count += 1
        else:
            budget_status = "ok"

        entries.append({
            "path": rel,
            "chars": len(content),
            "estimated_tokens": tok,
            "protected_category": protected_cat,
            "budget_status": budget_status,
        })

    entries.sort(key=lambda x: (-x["estimated_tokens"], x["path"]))
    return {
        "workspace": str(root),
        "files_scanned": len(entries),
        "total_estimated_tokens": total_tokens,
        "protected_files_count": protected_count,
        "warning_files_count": warn_count,
        "critical_files_count": crit_count,
        "budget_thresholds": {"warning": warn_thresh, "critical": crit_thresh},
        "top_files": entries[:clamped_top],
        "method": "ceil(characters/4)",
        "exact": False,
    }


def audit_workspace(workspace: str) -> dict[str, Any]:
    """Identify protected business/agent files, likely secrets (paths only), and oversized files."""
    root = safe_workspace(workspace)
    crit_thresh = DEFAULT_TOKEN_BUDGET["max_file_tokens_critical"]

    protected_files: list[dict[str, Any]] = []
    detected_secret_files: list[str] = []
    oversized_files: list[dict[str, Any]] = []

    for p in root.rglob("*"):
        if not p.is_file() or p.is_symlink():
            continue
        relparts = {part.lower() for part in p.parts}
        if relparts & SKIP_DIRS:
            continue
        rel = p.relative_to(root).as_posix()

        if is_secret_file(p):
            detected_secret_files.append(rel)
            continue

        if p.suffix.lower() not in TEXT_EXTS:
            continue
        try:
            if p.stat().st_size > DEFAULT_TOKEN_BUDGET["max_estimate_file_bytes"]:
                continue
            content = p.read_text(encoding="utf-8", errors="ignore")
            if "\x00" in content[:2000]:
                continue
        except OSError:
            continue

        tok = estimate_tokens(content)
        cat = classify_protected_file(rel)
        if cat:
            protected_files.append({
                "path": rel,
                "category": cat,
                "estimated_tokens": tok,
            })
        elif tok >= crit_thresh:
            oversized_files.append({
                "path": rel,
                "estimated_tokens": tok,
            })

    protected_files.sort(key=lambda x: (x["category"], x["path"]))
    detected_secret_files.sort()
    oversized_files.sort(key=lambda x: (-x["estimated_tokens"], x["path"]))

    return {
        "workspace": str(root),
        "protected_files_count": len(protected_files),
        "protected_files": protected_files,
        "detected_secret_files_count": len(detected_secret_files),
        "detected_secret_files": detected_secret_files,
        "oversized_files_count": len(oversized_files),
        "oversized_files": oversized_files,
        "safety_rules": [
            "Protected files (business rules, .resx, AGENTS.md, requirements) "
            "are never truncated or deleted.",
            "Secret files are skipped from search, estimate, and memory.",
            "Output optimizer preserves errors, SQL exceptions, stack traces, "
            "and test assertions.",
            "No external API calls or proxy traffic.",
        ],
    }


def doctor_check(workspace: str = "") -> dict[str, Any]:
    """Run read-only UTO environment and optional companion diagnostic checks."""
    companions: dict[str, dict[str, Any]] = {}
    for tool in ("rtk", "repomix", "git", "node", "uv"):
        resolved = shutil.which(tool)
        companions[tool] = {"installed": resolved is not None, "path": resolved}

    ws_check: dict[str, Any] | None = None
    if workspace:
        try:
            ws_path = safe_workspace(workspace)
            ws_check = {"valid": True, "path": str(ws_path), "error": None}
        except (ValueError, PermissionError) as exc:
            ws_check = {"valid": False, "path": workspace, "error": str(exc)}

    return {
        "status": "ok",
        "python_version": sys.version.split()[0],
        "sqlite_version": sqlite3.sqlite_version,
        "mcp_sdk_installed": importlib.util.find_spec("mcp") is not None,
        "data_home": str(data_home()),
        "memory_directory": str(memory_dir()),
        "stats_database": str(stats_db()),
        "uto_workspaces_env": os.environ.get("UTO_WORKSPACES", "").strip() or None,
        "workspace_check": ws_check,
        "companions": companions,
    }
