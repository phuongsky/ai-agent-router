from __future__ import annotations

import argparse

from mcp.server.fastmcp import FastMCP

from . import analysis, core, token_optimizer

mcp = FastMCP("ctxscribe")


@mcp.tool()
def ctxscribe_list_projects() -> dict:
    """List registered projects and their availability."""
    from pathlib import Path

    items = []
    for project in core.get_projects():
        root = Path(project["root"]).expanduser()
        items.append({
            "id": project["id"], "name": project.get("name", project["id"]),
            "root": str(root), "enabled": project.get("enabled", True),
            "exists": root.is_dir(),
        })
    return {"registry": str(core.REGISTRY_PATH), "projects": items}


@mcp.tool()
def ctxscribe_list_modules(project_id: str) -> dict:
    """List configured requirement modules for a registered project."""
    project = core.get_project(project_id)
    return {"project_id": project_id, "modules": [
        {"id": m["id"], "name": m.get("name", m["id"]), "file": m["file"],
         "aliases": m.get("aliases", [])}
        for m in core.get_modules(project)
    ]}


@mcp.tool()
def ctxscribe_classify(project_id: str, request_text: str,
                       ai_module: str = "", ai_type: str = "feature") -> dict:
    """Hybrid classification: agent semantic choice validated by local module rules."""
    return core.classify(project_id, request_text, ai_module, ai_type)


@mcp.tool()
def ctxscribe_save(project_id: str, request_text: str, ai_module: str,
                   title: str = "", description: str = "", ai_type: str = "feature",
                   acceptance_criteria: list[str] | None = None,
                   related_modules: list[str] | None = None) -> dict:
    """Validate and append a requirement to its registered Markdown destination."""
    return core.save_requirement(project_id, request_text, ai_module, title, description,
                                 ai_type, acceptance_criteria, related_modules)


@mcp.tool()
def ctxscribe_search(project_id: str, query: str, limit: int = 20) -> dict:
    """Search requirement Markdown files in a registered project."""
    return core.search_requirements(project_id, query, limit)


@mcp.tool()
def ctxscribe_analysis_find(project_id: str, query: str, module: str = "", limit: int = 5) -> dict:
    """Look up existing analyses BEFORE analyzing existing code, screens or modules.

    Returns a decision (use_cached | update_incremental | analyze_new), the matching hits with
    their TL;DR, and freshness computed from source hashes. Read-only (no network).
    """
    return analysis.find_analysis(project_id, query, module or None, limit)


@mcp.tool()
def ctxscribe_analysis_check(project_id: str, subject: str, module: str = "") -> dict:
    """Check whether a saved analysis is still fresh (code/doc hashes, web-link TTL)."""
    return analysis.check_analysis(project_id, subject, module or None, online=False)


@mcp.tool()
def ctxscribe_analysis_save(project_id: str, module: str, subject: str, sources: list[str],
                            body: str = "", title: str = "", aliases: list[str] | None = None,
                            agent: str = "", base_version: int = -1) -> dict:
    """Create/update the ONE canonical analysis for a subject (never write report.md).

    `sources` are project files (code, docx, pdf...) or http(s) URLs the analysis relies on.
    `body` needs a '## TL;DR' section; omit it to only re-baseline sources after verifying.
    """
    return analysis.save_analysis(
        project_id, module, subject, title=title, aliases=aliases, sources=sources,
        body=body or None, agent=agent, base_version=None if base_version < 0 else base_version,
    )


@mcp.tool()
def ctxscribe_estimate_tokens(text: str = "", file_path: str = "") -> dict:
    """Estimate tokens from supplied text or a local text file.

    Uses chars/4 heuristic, not exact model tokenization. Provide text OR file_path.
    """
    return token_optimizer.estimate_input(text=text, file_path=file_path)


@mcp.tool()
def ctxscribe_optimize_output(output: str, project: str = "") -> dict:
    """Safely reduce repetitive terminal/log output.

    Preserves all detected errors, warnings, failures, SQL exceptions, and stack-trace
    lines; returns original if preservation validation fails.
    """
    optimized, metrics = token_optimizer.optimize_output(output, project)
    return {"optimized_output": optimized, "metrics": metrics}


@mcp.tool()
def ctxscribe_search_context(
    workspace: str,
    query: str,
    max_results: int = 8,
    max_chars: int = 1800,
    include_globs: list[str] | None = None,
) -> dict:
    """Read-only lexical search over text source files in an explicitly supplied workspace.

    Set UTO_WORKSPACES to an os.pathsep-separated allow-list to restrict roots.
    """
    return token_optimizer.search_context(workspace, query, max_results, max_chars, include_globs)


@mcp.tool()
def ctxscribe_get_memory(
    project: str,
    scope: str = "project",
    query: str = "",
    limit: int = 10,
) -> dict:
    """Retrieve local project/session memory from the UTO data directory (``<data dir>/memory``).

    Read-only: does not create or modify memories.
    """
    return token_optimizer.get_memory(project, scope, query, limit)


@mcp.tool()
def ctxscribe_get_stats(days: int = 30, project: str = "") -> dict:
    """Get local UTO usage and estimated token savings by tool for the requested period."""
    return token_optimizer.get_stats(days, project)


# --- Legacy compatibility aliases (kept for 2 minor versions) ---

arr_list_projects = mcp.tool(name="arr_list_projects")(ctxscribe_list_projects)
arr_list_modules = mcp.tool(name="arr_list_modules")(ctxscribe_list_modules)
arr_classify = mcp.tool(name="arr_classify")(ctxscribe_classify)
arr_save = mcp.tool(name="arr_save")(ctxscribe_save)
arr_search = mcp.tool(name="arr_search")(ctxscribe_search)
arr_analysis_find = mcp.tool(name="arr_analysis_find")(ctxscribe_analysis_find)
arr_analysis_check = mcp.tool(name="arr_analysis_check")(ctxscribe_analysis_check)
arr_analysis_save = mcp.tool(name="arr_analysis_save")(ctxscribe_analysis_save)
uto_estimate_tokens = mcp.tool(name="uto_estimate_tokens")(ctxscribe_estimate_tokens)
uto_optimize_output = mcp.tool(name="uto_optimize_output")(ctxscribe_optimize_output)
uto_search_context = mcp.tool(name="uto_search_context")(ctxscribe_search_context)
uto_get_memory = mcp.tool(name="uto_get_memory")(ctxscribe_get_memory)
uto_get_stats = mcp.tool(name="uto_get_stats")(ctxscribe_get_stats)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", choices=["stdio"], default="stdio")
    parser.parse_args()
    core.ensure_home()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
