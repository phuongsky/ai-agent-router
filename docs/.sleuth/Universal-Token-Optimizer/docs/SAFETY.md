# Safety behavior

- UTO does not call external model APIs or proxy provider traffic.
- Search is read-only and can be constrained with `UTO_WORKSPACES`.
- Search skips common build/cache folders, symlinks, likely secret filenames, and files larger than 1 MB.
- Estimate reads at most 2 MB per file.
- Output optimizer preserves detected error/warning/failure/stack-trace lines and returns the original output if preservation validation fails.
- Memory retrieval is read-only. Memory files are local JSONL and should be user-curated.
- Stats are approximate (`characters/4`), not provider billing data.
- Review all MCP permissions and workspace roots before enabling in an IDE.
