# Module Discovery Guide

How to turn a codebase into a good `modules.json`. Read this before proposing modules.

## What a module is

A module is a **business area a product owner would name in a requirement**: Orders, Reports, Permissions, Notifications, Calendar. It is not a technical layer.

Exclude these as modules: `utils`, `common`, `helpers`, `lib`, `config`, `middleware`, `migrations`, `tests`, `scripts`, `docs`, `public`, `assets`, `vendor`, `node_modules`, build output (`dist`, `build`, `.next`, `target`, `bin`, `obj`), caches, and generated code.

Cross-cutting concerns (settings, auth plumbing, shared UI, logging) go into one `general` module.

## Where to look (in priority order)

1. **Existing docs**: `README`, `docs/`, `.requirement-router/requirements/`. Domain words already used by the team beat anything inferred.
2. **Routes / entry points**: route files, controllers, API resources, page folders, menu definitions, sidebar config.
3. **Domain models**: ORM models, entities, DB migrations, schema files. Table names are strong module signals.
4. **Feature folders**: `src/features/*`, `src/modules/*`, `app/*`, Django apps, NestJS modules, Spring packages, Rails `app/models`, Laravel `app/Http/Controllers`, Next.js `app/` or `pages/` segments.
5. **UI labels / i18n files**: menu and page titles reveal the product's own vocabulary and language.

Use the evidence from several sources before creating a module. One folder with a single file is usually part of a bigger module.

## Granularity

- Target 5–15 modules for a typical project. Fewer is better than many near-empty ones.
- Merge a small area into its parent business module (for example `invoice-items` into `invoices`).
- Split only when different people would own the requirements (for example `students` vs `teachers`).
- Monorepo: scan each app/package, but keep module IDs globally unique and prefix on collision (`admin-users`, `portal-users`).

## Field rules

| Field | Rule |
|---|---|
| `id` | Lowercase ASCII slug: `[a-z0-9]+(-[a-z0-9]+)*`, max 40 chars, unique. Use the English domain noun, plural when natural (`reports`, `orders`). |
| `name` | Human-readable English title (`Reports`). Check spelling; do not copy typos from folder names. |
| `file` | Relative POSIX path ending in `.md`, no `..`, not absolute. Follow the existing pattern in `list-modules`; default `.requirement-router/requirements/<id>/<id>-requirement.md`. |
| `aliases` | 4–8 lowercase terms (see below). |

### Aliases

Aliases drive keyword matching, so they must be specific.

- Always include: the `id`, the singular form, and the English `name` in lowercase.
- If the project docs, UI strings, or the user's messages are in a non-English language (or multilingual), add that language's terms (for diacritic languages, include variants both with and without diacritics). Only add a language the project actually uses.
- Prefer terms seen in the code or UI (route names, table names, menu labels) over invented synonyms.
- **No alias may appear in two modules.** `add-modules` rejects conflicts. When two modules legitimately overlap, keep the term on the more specific module only.
- Avoid generic words (`system`, `data`, `management`, `list`, `page`) outside the `general` module.

## Output to show the user (before writing)

A short table, one row per module:

| id | name | file | aliases | evidence |
|---|---|---|---|---|

`evidence` lists 1–3 paths that justify the module (for example `app/Http/Controllers/ReportController.php`, `database/migrations/*_create_reports_table.php`). It is for the user to judge the proposal and is **not** written to `modules.json` (schema version 1 has no such field).

Mention any area you deliberately merged or skipped and why.

## JSON passed to `add-modules`

```json
{
  "modules": [
    {
      "id": "reports",
      "name": "Reports",
      "file": ".requirement-router/requirements/reports/report-requirement.md",
      "aliases": ["report", "reports", "analytics", "statistics", "reporting"]
    }
  ]
}
```

Only `id`, `name`, `file`, `aliases`. Do not add other keys.

## Common mistakes to avoid

- Copy-pasting aliases from another module (for example giving `calendar` the aliases of `general`).
- Typos in `name` (`Calender`) or a `file` path that breaks the project's existing pattern.
- Creating one module per folder instead of per business area.
- Treating technical layers as modules.
- Overwriting or "cleaning up" existing modules during a refresh.

---

## Agent procedure (scan → modules.json)

`$ARR` = `uvx --from git+https://github.com/phuongsky/ai-agent-router arr`.

#### When to run

Run discovery when **any** of these is true:

- The project was just registered in Step 1 below (`arr register . --json` created a new `.requirement-router/modules.json`).
- `arr list-modules --json` returns no modules, or only the fallback `general` module.
- The user explicitly asks to scan, discover, sync, refresh, or regenerate modules.
- A request cannot be classified because no registered module fits (`needs_clarification` with no suitable `available_modules`). Offer discovery; do not run it silently.

Do **not** run discovery on every requirement capture.

#### Procedure

1. **Scan (read-only).** Prefer the CLI helper, which respects `.gitignore`, never reads secret files, and automatically synthesizes draft modules into `.requirement-router/new_modules.json`:

   ```bash
   $ARR scan --json
   ```

   If the command is unknown (older version) or fails, scan with your own file tools instead: project manifests (`package.json`, `pyproject.toml`, `composer.json`, `pom.xml`, `go.mod`, ...), top-level and `src/`/`app/` directories, routes/controllers/models/pages/features folders, and existing docs. Skip `.git`, `node_modules`, `vendor`, build outputs, caches, test fixtures, and any secret files (`.env*`, keys, credentials).

2. **Group into business modules.** Follow [references/module-discovery.md](module-discovery.md). In short: a module is something a product owner would name in a requirement (Orders, Reports, Permissions), not a technical layer (utils, middleware, config). Aim for 5–15 modules, merge tiny ones, and always keep a `general` module for cross-cutting concerns. Review the modules generated in `.requirement-router/new_modules.json`.

3. **Match the project's existing convention.** Read the current `list-modules` output. Reuse the same `file` path pattern as existing entries. If none exist, use `.requirement-router/requirements/<id>/<id>-requirement.md`.

4. **Propose, then confirm.** Show the user a compact table: `id`, `name`, `file`, `aliases`, and the evidence paths that justify each module (evidence is for the user only; never write it to `modules.json`). Ask for confirmation or edits in one message. Skip confirmation only if the user explicitly asked for fully automatic registration.

5. **Write through the CLI, never by editing the file.** If edits were confirmed, write them to `.requirement-router/new_modules.json` (or use a temporary JSON file), then run:

   ```bash
   $ARR add-modules --json
   ```

   (You can also pass `--modules-file "TEMP_JSON_PATH"` or `--modules-file new_modules.json`). Add `--dry-run` first when the user wants to preview.

   `add-modules` is append-only: it skips modules whose `id` already exists, rejects alias collisions and unsafe paths, and never changes or removes existing modules.

6. **Verify and report.** Run `arr list-modules --json` and report which modules were added, skipped, or rejected (with the reason). Remind the user that existing modules were left untouched and that they can edit `.requirement-router/modules.json` manually at any time.

#### Refresh mode

When re-scanning a project that already has modules, propose **only new** modules (no overlap by `id` or alias with registered ones). Never propose renaming, merging, or deleting registered modules; if you think one is wrong, tell the user and let them change it.
