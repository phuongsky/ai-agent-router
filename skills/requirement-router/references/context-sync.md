# Context Synchronization & Team Git Sharing Guide

How to share software requirements across team members and synchronize them into the context of multiple AI agents (Codex, Claude Code, Gemini CLI, Cursor).

---

## 1. Principles

1. **Git is the Source of Truth**:
   Requirements and `modules.json` are stored as version-controlled text files in the project repository. Git manages history, branches, merges, and conflict resolution naturally.
2. **Zero Auto-Commit**:
   The `requirement-router` skill never automatically stages, commits, pulls, or pushes Git changes. It only runs read-only status checks (`arr sync status`) and suggests commits to the user.
3. **Deterministic & Lightweight**:
   Agent context injection via `arr sync context` writes a deterministic index into `AGENTS.md` bounded by `<!-- arr:begin v1 -->` and `<!-- arr:end -->`. It keeps the block under 2 KiB so it fits easily within instruction budgets (such as Codex's 32 KiB cap).
4. **Offline & Privacy First**:
   Requirements remain within the repository; no data is sent to external cloud APIs unless explicitly bundled via `arr export` by the user.

---

## 2. Team Workflow with Git

### When saving requirements:
1. Ensure your local branch is up to date (`git pull`) before creating new requirements to minimize sequence ID collisions.
2. Save requirements via `arr save`.
3. Check what needs committing:
   ```bash
   uvx --from git+https://github.com/phuongsky/ai-agent-router arr sync status --json
   ```
4. Commit the modified requirement Markdown files and `modules.json` to Git using standard commit workflows.

### Resolving Parallel Branch Merges:
If two developers concurrently create requirements in the same module on different branches (e.g. both creating `REQ-STU-0002`):
- Run `arr sync status --json`.
- The `duplicate_ids` field will report the colliding ID and the exact file locations.
- Resolve the clash by editing the newer requirement heading to the next sequential ID before committing.

---

## 3. Synchronizing Agent Context (`arr sync context`)

Different AI tools discover project context through dedicated files in the workspace. When running `arr sync context --targets ...`, bare filenames first scan the project codebase (skipping `.git`, `node_modules`, `.venv`, `.requirement-router`) and update every matching file in place; if not found, each file is created inside its hidden folder (`.agent/`, `.claude/`, `.gemini/`, `.<name>/`, etc.) with a relative `@...` import pointing to `AGENTS.md`:

| Agent / Tool | Context File (when created) | Sync Strategy |
|---|---|---|
| **Codex CLI**, **Cursor**, **Amp** | `.agent/AGENTS.md` (or existing match) | Direct managed block: `<!-- arr:begin v1 --> ... <!-- arr:end -->` |
| **Claude Code** | `.claude/CLAUDE.md` (or existing match) | Relative import `@../.agent/AGENTS.md` / `@../AGENTS.md` (or `--inline` full block) |
| **Gemini CLI** | `.gemini/GEMINI.md` (or existing match) | Relative import `@../.agent/AGENTS.md` / `@../AGENTS.md` (or `--inline` full block) |

### Managed Block Format

Inside `AGENTS.md`:

```markdown
<!-- arr:begin v1 -->
### Requirements Index
Run `arr search --query "<keyword>"` before adding new requirements.
- **students**: `.requirement-router/requirements/students/student-requirement.md` (students, student)
- **teachers**: `.requirement-router/requirements/teachers/teacher-requirement.md` (teachers, teacher)
<!-- arr:end -->
```

### Safety Rules:
- Only lines strictly between `<!-- arr:begin v1 -->` and `<!-- arr:end -->` are touched.
- Existing file content before and after the block is preserved verbatim.
- If markers are corrupted (e.g. begin exists without end), execution stops with `MARKER_CORRUPT`.
- Running `arr sync context` multiple times produces identical, diff-clean output.

---

## 4. Exporting for Non-Git Users & Cloud AI (`arr export`)

For stakeholders who do not use Git (such as Product Managers, Business Analysts, or clients) or for feeding requirements into Claude Projects or Gemini Gems:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr export --bundle --json
```

- Consolidates all registered module requirements into `.requirement-router/export/requirements-bundle.md`.
- Includes a complete Table of Contents with jump links to every module.
- Generates a single self-contained document ready to upload to Google Drive, Dropbox, Gemini Gems, or Claude Projects.
