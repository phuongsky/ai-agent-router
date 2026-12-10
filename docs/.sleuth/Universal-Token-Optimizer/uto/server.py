from __future__ import annotations
import argparse
from mcp.server.fastmcp import FastMCP
from .core import estimate_tokens, optimize_output, search_context, get_memory, get_stats, safe_workspace

mcp=FastMCP('universal-token-optimizer')

@mcp.tool()
def uto_estimate_tokens(text:str='', file_path:str='') -> dict:
    """Estimate tokens from supplied text or a local text file. Uses chars/4 heuristic, not exact model tokenization. Provide text OR file_path."""
    if bool(text) == bool(file_path): raise ValueError('Provide exactly one of text or file_path.')
    if file_path:
        from pathlib import Path
        p=Path(file_path).expanduser().resolve()
        if not p.is_file(): raise ValueError('file_path must point to an existing file.')
        if p.stat().st_size>2_000_000: raise ValueError('File exceeds 2 MB safety limit.')
        text=p.read_text(encoding='utf-8',errors='replace')
    return {'characters':len(text),'estimated_tokens':estimate_tokens(text),'method':'ceil(characters/4)','exact':False}

@mcp.tool()
def uto_optimize_output(output:str, project:str='') -> dict:
    """Safely reduce repetitive terminal/log output. Preserves all detected errors, warnings, failures and stack-trace lines; returns original if preservation validation fails."""
    optimized,metrics=optimize_output(output,project)
    return {'optimized_output':optimized,'metrics':metrics}

@mcp.tool()
def uto_search_context(workspace:str, query:str, max_results:int=8, max_chars:int=1800, include_globs:list[str]|None=None) -> dict:
    """Read-only lexical search over text source files in an explicitly supplied workspace. Set UTO_WORKSPACES to an os.pathsep-separated allow-list to restrict roots."""
    return search_context(workspace,query,max_results,max_chars,include_globs)

@mcp.tool()
def uto_get_memory(project:str, scope:str='project', query:str='', limit:int=10) -> dict:
    """Retrieve local project/session memory from %LOCALAPPDATA%\\UTO\\data\\memory. Does not create or modify memories."""
    if scope not in ('project','session','all'): raise ValueError("scope must be 'project', 'session', or 'all'.")
    return get_memory(project,scope,query,limit)

@mcp.tool()
def uto_get_stats(days:int=30, project:str='') -> dict:
    """Get local UTO usage and estimated token savings by tool for the requested period."""
    return get_stats(days,project)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--transport',choices=['stdio'],default='stdio'); parser.parse_args()
    mcp.run(transport='stdio')

if __name__=='__main__': main()
