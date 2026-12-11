# Context Synchronization & Team Git Sharing Guide

How to share software requirements across team members and synchronize them into the context of multiple AI agents (Codex, Claude Code, Gemini CLI, Cursor).

---

## 1. Principles

1. **Git is the Source of Truth**:
   Requirements and `modules.json` are stored as version-controlled text files in the project repository. Git manages history, branches, merges, and conflict resolution naturally.
2. **Zero Auto-Commit**:
   The `requirement-router` skill never automatically stages, commits, pulls, or pushes Git changes. It only runs read-only status checks (`ctxscribe sync status`) and suggests commits to the user.
3. **Deterministic & Lightweight**:
   Agent context injection via `ctxscribe sync context` writes a deterministic index into `AGENTS.md` bounded by `<!-- arr:begin v1 -->` and `<!-- arr:end -->`. It keeps the block under 2 KiB so it fits easily within instruction budgets (such as Codex's 32 KiB cap).
4. **Offline & Privacy First**:
   Requirements remain within the repository; no data is sent to external cloud APIs unless explicitly bundled via `ctxscribe export` by the user.

---

## 2. Team Workflow with Git

### When saving requirements:
1. Ensure your local branch is up to date (`git pull`) before creating new requirements to minimize sequence ID collisions.
2. Save requirements via `ctxscribe save`.
3. Check what needs committing:
   ```bash
   uvx --from git+https://github.com/phuongsky/ai-agent-router ctxscribe sync status --json
   ```
4. Commit the modified requirement Markdown files and `modules.json` to Git using standard commit workflows.

### Resolving Parallel Branch Merges:
If two developers concurrently create requirements in the same module on different branches (e.g. both creating `REQ-STU-0002`):
- Run `ctxscribe sync status --json`.
- The `duplicate_ids` field will report the colliding ID and the exact file locations.
- Resolve the clash by editing the newer requirement heading to the next sequential ID before committing.

---

## 3. Synchronizing Agent Context (`ctxscribe sync context`)

Different AI tools discover project context through dedicated files in the workspace. When running `ctxscribe sync context --targets ...`, bare filenames first scan the project codebase (skipping `.git`, `node_modules`, `.venv`, `.ctxscribe`) and update every matching file in place; if not found, each file is created inside its hidden folder (`.agent/`, `.claude/`, `.gemini/`, `.<name>/`, etc.) with a relative `@...` import pointing to `AGENTS.md`:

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
Run `ctxscribe search --query "<keyword>"` before adding new requirements.
- **students**: `.ctxscribe/requirements/students/student-requirement.md` (students, student)
- **teachers**: `.ctxscribe/requirements/teachers/teacher-requirement.md` (teachers, teacher)
<!-- arr:end -->
```

### Safety Rules:
- Only lines strictly between `<!-- arr:begin v1 -->` and `<!-- arr:end -->` are touched.
- Existing file content before and after the block is preserved verbatim.
- If markers are corrupted (e.g. begin exists without end), execution stops with `MARKER_CORRUPT`.
- Running `ctxscribe sync context` multiple times produces identical, diff-clean output.

---

## 4. Exporting for Non-Git Users & Cloud AI (`ctxscribe export`)

For stakeholders who do not use Git (such as Product Managers, Business Analysts, or clients) or for feeding requirements into Claude Projects or Gemini Gems:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router ctxscribe export --bundle --json
```

- Consolidates all registered module requirements into `.ctxscribe/export/requirements-bundle.md`.
- Includes a complete Table of Contents with jump links to every module.
- Generates a single self-contained document ready to upload to Google Drive, Dropbox, Gemini Gems, or Claude Projects.

---

## 5. Agent procedure (share and sync)

`$ARR` = `uvx --from git+https://github.com/phuongsky/ai-agent-router ctxscribe`.


Requirements are plain Markdown in the project repo, so **Git is the source of truth**. There is no cloud upload. Other coding agents (Codex, Gemini CLI, Claude Code, Cursor) learn about the requirements from a small managed block in the project's `AGENTS.md`. Details: [references/context-sync.md](context-sync.md).

Run this section when the user asks to share, sync, or publish requirements, after module discovery, and when `ctxscribe sync status` shows a stale context block. Do not run it after every `save`.

#### 4.1 Git sharing (read-only)

1. Check what is shared and its Git state:

   ```bash
   $ARR sync status --json
   ```

   The file list comes from `modules.json` and each module's `file`; do not assume everything is under `.ctxscribe/`.

2. Report files with `git_state` of `modified` or `untracked` and suggest the user commit them. If a file is `ignored`, warn that it will not be shared and show the rule with `git check-ignore -v`; do not edit `.gitignore` unless asked.
3. If `duplicate_ids` is not empty (possible after merging parallel branches), report each clash and ask how to resolve it. Never renumber or edit requirement files yourself.
4. Allowed Git commands are read-only: `git status`, `git diff --stat`, `git check-ignore`. Run `git add`, `commit`, `push`, `pull`, or any state-changing command only if the user explicitly asks; then stage only the paths from `sync status`, show the proposed message first, and never push.

A teammate who clones the repo needs nothing else: `ctxscribe register .` (Step 1) keeps the committed `modules.json` untouched.

#### 4.2 Agent context block

Write or refresh the managed block so any agent can find the module map even without this skill:

```bash
$ARR sync context --dry-run --json
$ARR sync context --json
```

- Default target is `AGENTS.md` (discovers existing matches in the codebase, or creates `.agent/AGENTS.md` if absent). Add `--targets AGENTS.md,CLAUDE.md,GEMINI.md` if the team uses Claude Code or Gemini CLI (discovers existing files anywhere in the project or creates `.claude/CLAUDE.md`, `.gemini/GEMINI.md`, etc., injecting a relative `@...` import such as `@../.agent/AGENTS.md`; pass `--inline` if an import is not honored).
- Ask the user once before creating or first modifying a target file, showing the `--dry-run` result. When the managed block already exists, refreshing it after module changes needs no new confirmation; report what changed.
- Only text between the `arr:begin` / `arr:end` markers is ever changed. On `MARKER_CORRUPT`, stop and ask the user.
- Report `size_warning` if present.

#### 4.3 Exporting for Non-Git Stakeholders & Cloud AI

When product owners, business analysts, or clients need a consolidated view, or to upload knowledge into Claude Projects or Gemini Gems:

```bash
$ARR export --bundle --json
```

- Generates `.ctxscribe/export/requirements-bundle.md` containing all module requirements with a Table of Contents.
