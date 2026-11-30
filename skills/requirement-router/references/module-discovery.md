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
