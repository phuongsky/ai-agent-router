from __future__ import annotations

import argparse

from mcp.server.fastmcp import FastMCP

from . import core, token_optimizer

mcp = FastMCP("ai-requirement-router")


@mcp.tool()
def arr_list_projects() -> dict:
    """List registered projects and their availability."""
    items = []
    for project in core.get_projects():
        from pathlib import Path
        root = Path(project["root"]).expanduser()
        items.append({
            "id": project["id"], "name": project.get("name", project["id"]),
            "root": str(root), "enabled": project.get("enabled", True),
            "exists": root.is_dir()
        })
    return {"registry": str(core.REGISTRY_PATH), "projects": items}


@mcp.tool()
def arr_list_modules(project_id: str) -> dict:
    """List configured requirement modules for a registered project."""
    project = core.get_project(project_id)
    return {"project_id": project_id, "modules": [
        {"id": m["id"], "name": m.get("name", m["id"]), "file": m["file"],
         "aliases": m.get("aliases", [])}
        for m in core.get_modules(project)
    ]}


@mcp.tool()
def arr_classify(project_id: str, request_text: str,
                 ai_module: str = "", ai_type: str = "feature") -> dict:
    """Hybrid classification: agent semantic choice validated by local module rules."""
    return core.classify(project_id, request_text, ai_module, ai_type)


@mcp.tool()
def arr_save(project_id: str, request_text: str, ai_module: str,
             title: str = "", description: str = "", ai_type: str = "feature",
             acceptance_criteria: list[str] | None = None,
             related_modules: list[str] | None = None) -> dict:
    """Validate and append a requirement to its registered Markdown destination."""
    return core.save_requirement(project_id, request_text, ai_module, title, description,
                                 ai_type, acceptance_criteria, related_modules)


@mcp.tool()
def arr_search(project_id: str, query: str, limit: int = 20) -> dict:
    """Search requirement Markdown files in a registered project."""
    return core.search_requirements(project_id, query, limit)


@mcp.tool()
def uto_estimate_tokens(text: str = "", file_path: str = "") -> dict:
    """Estimate tokens from supplied text or a local text file.

    Uses chars/4 heuristic, not exact model tokenization. Provide text OR file_path.
    """
    return token_optimizer.estimate_input(text=text, file_path=file_path)


@mcp.tool()
def uto_optimize_output(output: str, project: str = "") -> dict:
    """Safely reduce repetitive terminal/log output.

    Preserves all detected errors, warnings, failures, SQL exceptions, and stack-trace
    lines; returns original if preservation validation fails.
    """
    optimized, metrics = token_optimizer.optimize_output(output, project)
    return {"optimized_output": optimized, "metrics": metrics}


@mcp.tool()
def uto_search_context(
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
def uto_get_memory(
    project: str,
    scope: str = "project",
    query: str = "",
    limit: int = 10,
) -> dict:
    """Retrieve local project/session memory from %LOCALAPPDATA%\\UTO\\data\\memory.

    Read-only: does not create or modify memories.
    """
    return token_optimizer.get_memory(project, scope, query, limit)


@mcp.tool()
def uto_get_stats(days: int = 30, project: str = "") -> dict:
    """Get local UTO usage and estimated token savings by tool for the requested period."""
    return token_optimizer.get_stats(days, project)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", choices=["stdio"], default="stdio")
    parser.parse_args()
    core.ensure_home()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
