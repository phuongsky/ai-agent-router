# CLI reference additions: `scan` and `add-modules`

Append these two sections to `references/cli-reference.md`. They follow the same JSON envelope as the other commands (`{"success", "data", "error"}`, exit `0` on success and `1` on failure).

## `arr scan`

Read-only summary of the workspace structure to help an agent infer business modules. Never reads file contents except manifest names; never reads or lists secret files.

```
arr scan [--project PROJECT_ID] [--max-depth N] [--max-entries N] --json
```

| Flag | Default | Meaning |
|---|---|---|
| `--project` | resolved from CWD | Project to scan (its registered root). |
| `--max-depth` | `3` | Directory depth to report. |
| `--max-entries` | `500` | Cap on reported paths to keep output small. |

Behavior:

- Respects `.gitignore` plus a built-in ignore list (`.git`, `node_modules`, `vendor`, `dist`, `build`, `.next`, `target`, `bin`, `obj`, `__pycache__`, `.venv`, `.idea`, `.vscode`, caches).
- Always skips `.env*`, `*.pem`, `*.key`, `id_rsa*`, `credentials*`, `secrets*`.
- Does not follow symlinks that leave the project root.

Success `data`:

```json
{
  "project_id": "my-app",
  "root": ".",
  "manifests": [{"path": "package.json", "kind": "node"}],
  "top_dirs": [{"path": "src", "file_count": 214}],
  "candidate_dirs": [
    {"path": "src/features/orders", "role": "feature", "file_count": 31},
    {"path": "app/Http/Controllers", "role": "controllers", "file_count": 18}
  ],
  "model_files": ["app/Models/Order.php"],
  "route_files": ["routes/web.php"],
  "docs": ["README.md", "docs/overview.md"],
  "truncated": false
}
```

`role` is one of `feature`, `module`, `controllers`, `models`, `routes`, `pages`, `components`, `migrations`, `docs`, `other`.

Errors: `PROJECT_UNRESOLVED`, `INVALID_ARGUMENT`.

## `arr add-modules`

Append-only registration of new modules in the project's `.requirement-router/modules.json`.

```
arr add-modules (--modules-file PATH | --modules-file -) [--project PROJECT_ID] [--dry-run] --json
```

| Flag | Meaning |
|---|---|
| `--modules-file PATH` | JSON file with `{"modules": [{id, name, file, aliases}]}`. `-` reads stdin. Preferred for cross-shell safety. |
| `--project` | Target project when not resolvable from CWD. |
| `--dry-run` | Validate and report, write nothing. |

Validation per module:

- `id`: matches `^[a-z0-9]+(-[a-z0-9]+)*$`, length ≤ 40.
- `name`: non-empty string.
- `file`: relative POSIX path ending in `.md`; no `..`, no absolute path, no drive letter; must resolve inside the project root.
- `aliases`: list of non-empty strings; lowercased, trimmed, de-duplicated by the CLI.
- No unknown keys.

Merge rules:

- If `id` already exists: skip (`skipped_existing`), never modify the existing entry.
- If any alias equals an alias or `id` of another module (existing or in the same batch): reject that module (`ALIAS_CONFLICT`) and continue with the rest.
- Existing modules are never changed, reordered, or removed. New modules are appended in input order.
- Writes atomically (temp file + rename). Creates `modules.json` with `schema_version: 1` if missing. Does not create requirement `.md` files; those are created on first `save`.
- If nothing is added, the file is left byte-for-byte unchanged.

Success `data`:

```json
{
  "project_id": "my-app",
  "dry_run": false,
  "added": ["orders", "calendar"],
  "skipped": [{"id": "reports", "reason": "skipped_existing"}],
  "rejected": [
    {"id": "billing", "code": "ALIAS_CONFLICT", "message": "alias 'invoice' already used by module 'orders'"}
  ],
  "total_modules": 7
}
```

`success` is `true` even when some modules are skipped or rejected, as long as the input was valid and the file was handled correctly. It is `false` only for whole-request errors.

Errors: `PROJECT_UNRESOLVED`, `INVALID_SCHEMA`, `FILE_NOT_FOUND`, `UNSAFE_PATH` (when every module is rejected for path safety), `WRITE_FAILED`.

## Compatibility note

Older pinned versions of the router will answer `unknown command` for `scan` and `add-modules`. The skill falls back to scanning with the agent's own file tools, but there is no safe fallback for writing modules; in that case tell the user to upgrade the router or add the modules by hand.
